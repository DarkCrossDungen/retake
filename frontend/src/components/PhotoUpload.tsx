import { useState, useRef, useCallback, useEffect } from 'react';

const API_BASE = 'http://localhost:8000';

interface PhotoUploadProps {
  onExtracted: (data: any) => void;
  addLog: (msg: string) => void;
}

interface ExtractedRecord {
  customer_name: string;
  phone: string;
  date: string;
  items_summary: string;
  total_quantity: number;
  subtotal: number;
  discount: number;
  total_amount: number;
  payment_method: string;
  [key: string]: any;
}

export default function PhotoUpload({ onExtracted, addLog }: PhotoUploadProps) {
  const [photos, setPhotos] = useState<File[]>([]);
  const [previews, setPreviews] = useState<string[]>([]);
  const [jobId, setJobId] = useState<string | null>(null);
  const [status, setStatus] = useState<'idle' | 'uploading' | 'processing' | 'done' | 'error'>('idle');
  const [progress, setProgress] = useState({ current: 0, total: 0, stage: '' });
  const [error, setError] = useState<string | null>(null);
  const [extractedCount, setExtractedCount] = useState(0);
  const [records, setRecords] = useState<ExtractedRecord[]>([]);
  const [editingCell, setEditingCell] = useState<{ row: number; field: string } | null>(null);
  const [ollamaStatus, setOllamaStatus] = useState<'checking' | 'online' | 'offline'>('checking');
  const fileInputRef = useRef<HTMLInputElement>(null);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  // Check Ollama status on mount
  useEffect(() => {
    fetch(`${API_BASE}/health`, { signal: AbortSignal.timeout(3000) })
      .then(r => r.json())
      .then(() => {
        setOllamaStatus('online');
      })
      .catch(() => {
        setOllamaStatus('offline');
      });
  }, []);

  // Cleanup polling on unmount
  useEffect(() => {
    return () => {
      if (pollRef.current) clearInterval(pollRef.current);
    };
  }, []);

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    const files = Array.from(e.dataTransfer.files).filter(f =>
      f.type.startsWith('image/')
    );
    if (files.length === 0) return;
    addPhotos(files);
  }, []);

  const addPhotos = useCallback((newFiles: File[]) => {
    setPhotos(prev => [...prev, ...newFiles]);
    newFiles.forEach(file => {
      const reader = new FileReader();
      reader.onload = (e) => {
        setPreviews(prev => [...prev, e.target?.result as string]);
      };
      reader.readAsDataURL(file);
    });
    addLog(`> Added ${newFiles.length} photo(s)`);
  }, [addLog]);

  const removePhoto = useCallback((index: number) => {
    setPhotos(prev => prev.filter((_, i) => i !== index));
    setPreviews(prev => prev.filter((_, i) => i !== index));
  }, []);

  const startExtraction = useCallback(async () => {
    if (photos.length === 0) return;

    setStatus('uploading');
    setProgress({ current: 0, total: photos.length, stage: 'uploading' });
    addLog(`>>> Uploading ${photos.length} receipt photos...`);

    try {
      // Step 1: Upload photos
      const formData = new FormData();
      photos.forEach(file => formData.append('files', file));

      const uploadRes = await fetch(`${API_BASE}/api/ocr/upload`, {
        method: 'POST',
        body: formData,
      });

      if (!uploadRes.ok) {
        const errData = await uploadRes.json().catch(() => ({}));
        throw new Error(errData.detail || 'Upload failed');
      }
      const uploadData = await uploadRes.json();
      const id = uploadData.job_id;
      setJobId(id);
      addLog(`Upload complete. Job ID: ${id}`);

      // Step 2: Start processing
      setStatus('processing');
      setProgress({ current: 0, total: photos.length, stage: 'starting GLM-OCR' });
      addLog('>>> GLM-OCR is analyzing photos... (this may take a minute)');

      // Start processing (don't await - we'll poll for status)
      fetch(`${API_BASE}/api/ocr/process/${id}`, { method: 'POST' }).catch(() => {});

      // Step 3: Poll for progress
      await new Promise<void>((resolve, reject) => {
        pollRef.current = setInterval(async () => {
          try {
            const statusRes = await fetch(`${API_BASE}/api/ocr/status/${id}`);
            if (!statusRes.ok) return;

            const statusData = await statusRes.json();
            setProgress({
              current: statusData.progress?.current || 0,
              total: statusData.progress?.total || photos.length,
              stage: statusData.progress?.stage || 'processing',
            });

            if (statusData.status === 'completed' || statusData.status === 'completed_empty') {
              if (pollRef.current) clearInterval(pollRef.current);
              resolve();
            } else if (statusData.status === 'failed') {
              if (pollRef.current) clearInterval(pollRef.current);
              reject(new Error(statusData.error || 'Processing failed'));
            }
          } catch {
            // Poll error - keep trying
          }
        }, 2000); // Poll every 2 seconds
      });

      // Step 4: Get preview
      const previewRes = await fetch(`${API_BASE}/api/ocr/preview/${id}`);
      const previewData = await previewRes.json();

      setStatus('done');
      setExtractedCount(previewData.record_count);
      setRecords(previewData.rows || []);
      setProgress({ current: photos.length, total: photos.length, stage: 'complete' });
      addLog(`[OK] Extracted ${previewData.record_count} records from ${photos.length} photos`);

      if (previewData.confidence_report) {
        const cr = previewData.confidence_report;
        addLog(`  Quality: ${cr.overall_quality} | Success: ${cr.successful_extractions}/${cr.total_photos}`);
        if (cr.low_confidence_entries > 0) {
          addLog(`  [WARN] ${cr.low_confidence_entries} entries need manual review`);
        }
      }

      onExtracted(previewData);
    } catch (err: any) {
      setStatus('error');
      setError(err.message);
      addLog(`[ERROR] ${err.message}`);
    }
  }, [photos, addLog, onExtracted]);

  const handleCellEdit = useCallback((rowIndex: number, field: string, value: string) => {
    setRecords(prev => {
      const updated = [...prev];
      updated[rowIndex] = { ...updated[rowIndex], [field]: value };
      return updated;
    });
  }, []);

  const saveEdits = useCallback(async () => {
    if (!jobId) return;
    addLog('Saving edits...');
    // In a real app, you'd send each edit to the backend
    // For now, we just keep the local state
    addLog('[OK] Edits saved locally');
  }, [jobId, addLog]);

  const downloadFile = useCallback(() => {
    if (jobId) {
      window.open(`${API_BASE}/api/ocr/download/${jobId}`, '_blank');
      addLog('Downloading Excel file...');
    }
  }, [jobId, addLog]);

  const reset = useCallback(() => {
    setPhotos([]);
    setPreviews([]);
    setJobId(null);
    setStatus('idle');
    setProgress({ current: 0, total: 0, stage: '' });
    setError(null);
    setExtractedCount(0);
    setRecords([]);
    setEditingCell(null);
  }, []);

  return (
    <div style={{
      padding: '16px',
      height: '100%',
      display: 'flex',
      flexDirection: 'column',
      gap: '12px',
      overflow: 'auto',
    }}>
      {/* Title */}
      <div style={{
        fontFamily: 'var(--font-sans)',
        fontWeight: 600,
        fontSize: 14,
        color: 'var(--text-primary)',
        display: 'flex',
        alignItems: 'center',
        gap: 8,
      }}>
        Receipt Photo Scanner
        {ollamaStatus === 'offline' && (
          <span style={{
            fontSize: 10,
            background: '#FFF0F0',
            color: '#C0392B',
            padding: '2px 6px',
            borderRadius: 4,
          }}>
            Ollama offline
          </span>
        )}
      </div>

      {/* Ollama Warning */}
      {ollamaStatus === 'offline' && (
        <div style={{
          background: '#FFF8E1',
          border: '1px solid #FFE082',
          borderRadius: 'var(--radius-sm)',
          padding: '8px 12px',
          fontSize: 11,
          color: '#8D6E00',
          lineHeight: 1.5,
        }}>
          <strong>Ollama is not running.</strong><br />
          Install from <span style={{ fontFamily: 'monospace' }}>https://ollama.com/download</span><br />
          Then run: <span style={{ fontFamily: 'monospace', background: '#FFF', padding: '1px 4px', borderRadius: 3 }}>ollama pull glm-ocr</span>
        </div>
      )}

      {/* Drop Zone */}
      <div
        onDrop={handleDrop}
        onDragOver={(e) => e.preventDefault()}
        onClick={() => fileInputRef.current?.click()}
        style={{
          border: '2px dashed var(--border-soft)',
          borderRadius: 'var(--radius-md)',
          padding: '20px',
          textAlign: 'center',
          cursor: 'pointer',
          background: 'var(--bg-card)',
          transition: 'border-color 0.2s',
        }}
        onMouseEnter={(e) => (e.currentTarget.style.borderColor = 'var(--text-accent)')}
        onMouseLeave={(e) => (e.currentTarget.style.borderColor = 'var(--border-soft)')}
      >
        <div style={{ fontSize: 24, marginBottom: 6 }}>Drop receipt/bill photos here</div>
        <div style={{ fontWeight: 500, fontSize: 13, marginBottom: 4 }}>
          or click to browse
        </div>
        <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>
          JPG, PNG - up to 50 photos
        </div>
      </div>

      {/* Photo Previews */}
      {photos.length > 0 && (
        <div style={{
          display: 'flex',
          gap: 6,
          flexWrap: 'wrap',
          maxHeight: 100,
          overflowY: 'auto',
          padding: '4px 0',
        }}>
          {previews.map((src, i) => (
            <div key={i} style={{
              position: 'relative',
              width: 50,
              height: 50,
              borderRadius: 6,
              overflow: 'hidden',
              border: '1px solid var(--border-soft)',
              flexShrink: 0,
            }}>
              <img src={src} alt="" style={{
                width: '100%',
                height: '100%',
                objectFit: 'cover',
              }} />
              <button
                onClick={(e) => { e.stopPropagation(); removePhoto(i); }}
                style={{
                  position: 'absolute',
                  top: 2,
                  right: 2,
                  width: 14,
                  height: 14,
                  borderRadius: '50%',
                  background: 'rgba(0,0,0,0.6)',
                  color: 'white',
                  border: 'none',
                  cursor: 'pointer',
                  fontSize: 9,
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                }}
              >
                x
              </button>
            </div>
          ))}
        </div>
      )}

      {/* Photo count */}
      {photos.length > 0 && (
        <div style={{ fontSize: 11, color: 'var(--text-secondary)', textAlign: 'center' }}>
          {photos.length} photo{photos.length !== 1 ? 's' : ''} selected
        </div>
      )}

      {/* Status / Progress */}
      {(status === 'uploading' || status === 'processing') && (
        <div style={{
          background: 'var(--bg-card)',
          borderRadius: 'var(--radius-sm)',
          padding: '10px 12px',
          border: '1px solid var(--border-soft)',
        }}>
          <div style={{
            fontSize: 11,
            fontWeight: 500,
            marginBottom: 6,
            color: 'var(--text-accent)',
          }}>
            {status === 'uploading' ? 'Uploading...' : 'GLM-OCR analyzing...'}
          </div>
          <div style={{
            height: 4,
            background: 'var(--bg-sidebar)',
            borderRadius: 2,
            overflow: 'hidden',
          }}>
            <div style={{
              height: '100%',
              background: 'var(--text-accent)',
              borderRadius: 2,
              transition: 'width 0.3s',
              width: progress.total > 0
                ? `${(progress.current / progress.total) * 100}%`
                : '30%',
            }} />
          </div>
          <div style={{ fontSize: 10, color: 'var(--text-muted)', marginTop: 4 }}>
            {progress.stage} {progress.current}/{progress.total}
          </div>
        </div>
      )}

      {/* Error */}
      {status === 'error' && (
        <div style={{
          background: '#FFF0F0',
          border: '1px solid #FFD0D0',
          borderRadius: 'var(--radius-sm)',
          padding: '8px 12px',
          fontSize: 11,
          color: '#C0392B',
          lineHeight: 1.5,
        }}>
          <strong>Error:</strong> {error}
          {error?.includes('refused') && (
            <div style={{ marginTop: 4, fontSize: 10 }}>
              Make sure Ollama is running: <span style={{ fontFamily: 'monospace' }}>ollama serve</span>
            </div>
          )}
        </div>
      )}

      {/* Success */}
      {status === 'done' && (
        <div style={{
          background: '#F0FFF0',
          border: '1px solid #D0FFD0',
          borderRadius: 'var(--radius-sm)',
          padding: '8px 12px',
          fontSize: 11,
          color: '#2B8A3E',
        }}>
          Extracted {extractedCount} records successfully
        </div>
      )}

      {/* Editable Data Table */}
      {status === 'done' && records.length > 0 && (
        <div style={{
          background: 'var(--bg-card)',
          borderRadius: 'var(--radius-sm)',
          border: '1px solid var(--border-soft)',
          overflow: 'auto',
          maxHeight: 300,
        }}>
          <div style={{
            padding: '6px 10px',
            fontSize: 11,
            fontWeight: 500,
            borderBottom: '1px solid var(--border-soft)',
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
          }}>
            <span>Extracted Data (click cell to edit)</span>
            <button
              onClick={saveEdits}
              style={{
                fontSize: 10,
                padding: '2px 8px',
                background: 'var(--text-primary)',
                color: 'white',
                border: 'none',
                borderRadius: 3,
                cursor: 'pointer',
              }}
            >
              Save Edits
            </button>
          </div>
          <table style={{
            width: '100%',
            fontSize: 10,
            borderCollapse: 'collapse',
          }}>
            <thead>
              <tr style={{ background: '#F5F5F5' }}>
                {['#', 'Name', 'Phone', 'Date', 'Items', 'Total'].map(h => (
                  <th key={h} style={{
                    padding: '4px 6px',
                    textAlign: 'left',
                    borderBottom: '1px solid var(--border-soft)',
                    fontWeight: 500,
                    whiteSpace: 'nowrap',
                  }}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {records.map((row, i) => (
                <tr key={i} style={{ background: i % 2 === 0 ? '#FAFAFA' : 'white' }}>
                  <td style={{ padding: '3px 6px', borderBottom: '1px solid #F0F0F0' }}>{i + 1}</td>
                  {[
                    { field: 'customer_name', value: row.customer_name },
                    { field: 'phone', value: row.phone },
                    { field: 'date', value: row.date },
                    { field: 'items_summary', value: row.items_summary },
                    { field: 'total_amount', value: row.total_amount },
                  ].map(({ field, value }) => (
                    <td
                      key={field}
                      onClick={() => setEditingCell({ row: i, field })}
                      style={{
                        padding: '3px 6px',
                        borderBottom: '1px solid #F0F0F0',
                        cursor: 'pointer',
                        maxWidth: 120,
                        overflow: 'hidden',
                        textOverflow: 'ellipsis',
                        whiteSpace: 'nowrap',
                        background: editingCell?.row === i && editingCell?.field === field
                          ? '#FFF8E1'
                          : 'transparent',
                      }}
                    >
                      {editingCell?.row === i && editingCell?.field === field ? (
                        <input
                          autoFocus
                          type="text"
                          value={value ?? ''}
                          onChange={(e) => handleCellEdit(i, field, e.target.value)}
                          onBlur={() => setEditingCell(null)}
                          onKeyDown={(e) => {
                            if (e.key === 'Enter') setEditingCell(null);
                          }}
                          style={{
                            width: '100%',
                            fontSize: 10,
                            padding: '1px 2px',
                            border: '1px solid var(--text-accent)',
                            borderRadius: 2,
                            outline: 'none',
                          }}
                        />
                      ) : (
                        String(value ?? '')
                      )}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Action Buttons */}
      <div style={{ display: 'flex', gap: 6, marginTop: 'auto' }}>
        {status === 'idle' && photos.length > 0 && (
          <button
            onClick={startExtraction}
            disabled={ollamaStatus === 'offline'}
            style={{
              flex: 1,
              padding: '8px 12px',
              background: ollamaStatus === 'offline' ? '#CCC' : 'var(--text-primary)',
              color: 'white',
              border: 'none',
              borderRadius: 'var(--radius-sm)',
              fontFamily: 'var(--font-sans)',
              fontWeight: 500,
              fontSize: 12,
              cursor: ollamaStatus === 'offline' ? 'not-allowed' : 'pointer',
            }}
          >
            {ollamaStatus === 'offline' ? 'Ollama Required' : `Extract Data from ${photos.length} Photos`}
          </button>
        )}

        {status === 'done' && (
          <>
            <button
              onClick={downloadFile}
              style={{
                flex: 1,
                padding: '8px 12px',
                background: '#2B8A3E',
                color: 'white',
                border: 'none',
                borderRadius: 'var(--radius-sm)',
                fontFamily: 'var(--font-sans)',
                fontWeight: 500,
                fontSize: 12,
                cursor: 'pointer',
              }}
            >
              Download Excel
            </button>
            <button
              onClick={reset}
              style={{
                padding: '8px 12px',
                background: 'var(--bg-card)',
                color: 'var(--text-secondary)',
                border: '1px solid var(--border-soft)',
                borderRadius: 'var(--radius-sm)',
                fontFamily: 'var(--font-sans)',
                fontWeight: 500,
                fontSize: 12,
                cursor: 'pointer',
              }}
            >
              New Scan
            </button>
          </>
        )}
      </div>

      {/* Hidden input */}
      <input
        ref={fileInputRef}
        type="file"
        accept="image/*"
        multiple
        style={{ display: 'none' }}
        onChange={(e) => {
          const files = Array.from(e.target.files || []);
          if (files.length > 0) addPhotos(files);
          e.target.value = '';
        }}
      />
    </div>
  );
}
