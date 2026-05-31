import { useState, useEffect, useRef, useCallback } from 'react';
import Header from './components/Header';
import Sidebar from './components/Sidebar';
import StageCard from './components/StageCard';
import SpreadsheetGrid from './components/SpreadsheetGrid';
import PhotoUpload from './components/PhotoUpload';
import type { GridPreview, Config } from './types';
import { STAGE_NAMES } from './types';

const API_BASE = 'http://localhost:8000';

export default function App() {
  const [currentStage, setCurrentStage] = useState(1);
  const [completedStages, setCompletedStages] = useState<number[]>([]);
  const [gridData, setGridData] = useState<GridPreview | null>(null);
  const [fileName, setFileName] = useState<string | null>(null);
  const [isProcessing, setIsProcessing] = useState(false);
  const [backendOnline, setBackendOnline] = useState(false);
  const [commandText, setCommandText] = useState('');
  const [showSettings, setShowSettings] = useState(false);
  const [log, setLog] = useState<string[]>([]);
  const [stageLogs, setStageLogs] = useState<Record<number, string[]>>({
    1: [], 2: [], 3: [], 4: [], 5: [],
  });
  const [config, setConfig] = useState<Config>({
    provider: 'ollama',
    model: 'tinyllama',
    openai_key: '',
    anthropic_key: '',
  });
  const [activeTab, setActiveTab] = useState<'spreadsheet' | 'scanner'>('spreadsheet');

  const fileInputRef = useRef<HTMLInputElement>(null);
  const logEndRef = useRef<HTMLDivElement>(null);
  const commandInputRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    logEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [log]);

  useEffect(() => {
    const checkHealth = () => {
      fetch(`${API_BASE}/health`, { signal: AbortSignal.timeout(3000) })
        .then(r => r.json())
        .then(() => setBackendOnline(true))
        .catch(() => setBackendOnline(false));
    };

    checkHealth();
    const interval = setInterval(checkHealth, 5000);

    fetch(`${API_BASE}/api/config`)
      .then(r => r.json())
      .then(data => {
        if (data && data.provider) setConfig(data);
      })
      .catch(() => {});

    return () => clearInterval(interval);
  }, []);

  const addLog = useCallback((msg: string) => {
    setLog(prev => [...prev, msg]);
  }, []);

  const addStageLog = useCallback((stage: number, msg: string) => {
    setStageLogs(prev => ({
      ...prev,
      [stage]: [...(prev[stage] || []), msg],
    }));
  }, []);

  const fetchPreview = useCallback(async () => {
    try {
      const res = await fetch(`${API_BASE}/api/preview`);
      if (res.ok) {
        const data = await res.json();
        if (data && data.headers && data.headers.length > 0) {
          setGridData(data);
        }
      }
    } catch {}
  }, []);

  const handleUpload = useCallback(() => {
    fileInputRef.current?.click();
  }, []);

  const handleFileSelected = useCallback(async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setFileName(file.name);
    addLog(`> Uploaded: ${file.name}`);

    const formData = new FormData();
    formData.append('file', file);

    try {
      const res = await fetch(`${API_BASE}/api/upload`, {
        method: 'POST',
        body: formData,
      });
      if (res.ok) {
        addLog(`File loaded: ${file.name}`);
        await fetchPreview();
      } else {
        addLog('Upload failed');
      }
    } catch {
      addLog('Backend unreachable for upload');
    }

    e.target.value = '';
  }, [addLog, fetchPreview]);

  const handleSend = useCallback(async () => {
    const text = commandText.trim();
    if (!text || isProcessing) return;

    setIsProcessing(true);
    addLog(`> ${text}`);

    try {
      const res = await fetch(`${API_BASE}/api/run-stage`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ command: text, stage: currentStage }),
      });

      const data = await res.json();

      if (data.status === 'ok') {
        data.log?.forEach((entry: string) => {
          addLog(entry);
          addStageLog(currentStage, entry);
        });

        if (data.preview) {
          setGridData(data.preview);
        }

        setCompletedStages(prev => [...prev, currentStage]);

        if (currentStage < 5) {
          setCurrentStage(c => c + 1);
          addLog(`→ Moving to Stage ${currentStage + 1}: ${STAGE_NAMES[currentStage]}`);
        } else {
          addLog('✓ All 5 stages complete. Ready to export.');
        }
      } else {
        addLog(`Error: ${data.detail || 'Unknown error'}`);
      }
    } catch (err) {
      addLog('Backend unreachable. Make sure the Python server is running.');
    } finally {
      setIsProcessing(false);
      setCommandText('');
      commandInputRef.current?.focus();
    }
  }, [commandText, currentStage, isProcessing, addLog, addStageLog]);

  const handleExport = useCallback(async () => {
    addLog('Downloading SheetAgent_Output.xlsx...');
    try {
      const res = await fetch(`${API_BASE}/api/download`);
      if (!res.ok) {
        addLog('Export failed — server error');
        return;
      }
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'SheetAgent_Output.xlsx';
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
      addLog('Download started');
    } catch {
      addLog('Export failed — backend unreachable');
    }
  }, [addLog]);

  const handleApprove = useCallback(async (stage: number) => {
    addLog(`✓ Stage ${stage} approved`);
    if (stage < 5) {
      setCurrentStage(c => c + 1);
      addLog(`→ Moving to Stage ${stage + 1}: ${STAGE_NAMES[stage]}`);
    } else {
      addLog('✓ All 5 stages complete. Ready to export.');
    }
  }, [addLog]);

  const handleReject = useCallback((stage: number) => {
    addLog(`↻ Stage ${stage} needs revision. Type your changes.`);
    commandInputRef.current?.focus();
  }, [addLog]);

  const handlePhotoExtracted = useCallback((data: any) => {
    if (data && data.rows) {
      setGridData({
        title: data.title || 'Receipts Data',
        headers: data.headers || [],
        rows: data.rows.map((row: any) =>
          Object.values(row).map((val: any) => ({
            value: String(val ?? ''),
            style: { align: 'left' as const },
          }))
        ),
        columnWidths: data.columns?.map((c: any) => c.width || 120) || [],
      });
      addLog(`✓ Loaded ${data.record_count} records into spreadsheet`);
    }
  }, [addLog]);

  const handleConfigSave = useCallback(async () => {
    try {
      const res = await fetch(`${API_BASE}/api/config`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(config),
      });
      if (res.ok) {
        addLog('Configuration saved');
        setShowSettings(false);
      } else {
        addLog('Failed to save config');
      }
    } catch {
      addLog('Backend unreachable');
    }
  }, [config, addLog]);

  const handleRunAllStages = useCallback(async () => {
    if (isProcessing) return;
    addLog('>>> Running all 5 stages sequentially...');
    setIsProcessing(true);

    for (let stage = 1; stage <= 5; stage++) {
      setCurrentStage(stage);
      addLog(`--- Stage ${stage}: ${STAGE_NAMES[stage]} ---`);
      try {
        const res = await fetch(`${API_BASE}/api/run-stage`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ command: `Auto-run stage ${stage}: ${STAGE_NAMES[stage]}`, stage }),
        });
        const data = await res.json();
        if (data.status === 'ok') {
          data.log?.forEach((entry: string) => {
            addLog(entry);
            addStageLog(stage, entry);
          });
          if (data.preview) setGridData(data.preview);
          setCompletedStages(prev => [...prev, stage]);
        }
      } catch {
        addLog(`Stage ${stage} failed — backend unreachable`);
        break;
      }
    }

    setIsProcessing(false);
    addLog('✓ All stages completed');
  }, [isProcessing, addLog, addStageLog]);

  const stageStatus = (num: number): 'idle' | 'active' | 'done' => {
    if (completedStages.includes(num)) return 'done';
    if (currentStage === num) return 'active';
    return 'idle';
  };

  return (
    <div className="app-shell">
      <Header
        fileName={fileName}
        stage={currentStage}
        isProcessing={isProcessing}
        backendOnline={backendOnline}
        onUpload={handleUpload}
        onExport={handleExport}
        onSettings={() => setShowSettings(true)}
      />

      <div className="app-body">
        <Sidebar currentStage={currentStage} completedStages={completedStages} />

        <main className="main-content">
          {/* Tab Switcher */}
          <div style={{
            display: 'flex',
            gap: 0,
            borderBottom: '1px solid var(--border-soft)',
            background: 'var(--bg-sidebar)',
            flexShrink: 0,
          }}>
            <button
              onClick={() => setActiveTab('spreadsheet')}
              style={{
                padding: '8px 16px',
                background: activeTab === 'spreadsheet' ? 'var(--bg-card)' : 'transparent',
                border: 'none',
                borderBottom: activeTab === 'spreadsheet' ? '2px solid var(--text-accent)' : '2px solid transparent',
                fontFamily: 'var(--font-sans)',
                fontWeight: activeTab === 'spreadsheet' ? 600 : 400,
                fontSize: 12,
                color: activeTab === 'spreadsheet' ? 'var(--text-primary)' : 'var(--text-muted)',
                cursor: 'pointer',
              }}
            >
              📊 Spreadsheet Builder
            </button>
            <button
              onClick={() => setActiveTab('scanner')}
              style={{
                padding: '8px 16px',
                background: activeTab === 'scanner' ? 'var(--bg-card)' : 'transparent',
                border: 'none',
                borderBottom: activeTab === 'scanner' ? '2px solid var(--text-accent)' : '2px solid transparent',
                fontFamily: 'var(--font-sans)',
                fontWeight: activeTab === 'scanner' ? 600 : 400,
                fontSize: 12,
                color: activeTab === 'scanner' ? 'var(--text-primary)' : 'var(--text-muted)',
                cursor: 'pointer',
              }}
            >
              📷 Photo Scanner
            </button>
          </div>

          {/* Spreadsheet Artifact */}
          <div className="artifact-panel">
            {activeTab === 'spreadsheet' ? (
              <SpreadsheetGrid data={gridData} />
            ) : (
              <PhotoUpload onExtracted={handlePhotoExtracted} addLog={addLog} />
            )}
          </div>

          {/* Agent Stage Cards */}
          <div className="agents-row">
            {STAGE_NAMES.map((name, i) => {
              const num = i + 1;
              return (
                <StageCard
                  key={num}
                  num={num}
                  name={name}
                  status={stageStatus(num)}
                  log={stageLogs[num] || []}
                  onApprove={stageStatus(num) === 'active' && !isProcessing ? () => handleApprove(num) : undefined}
                  onReject={stageStatus(num) === 'active' && !isProcessing ? () => handleReject(num) : undefined}
                />
              );
            })}
          </div>

          {/* Command Input */}
          <div className="command-area">
            <div className="command-input-wrapper">
              <textarea
                ref={commandInputRef}
                className="command-input"
                placeholder="Describe what you want to build from your data..."
                value={commandText}
                onChange={e => setCommandText(e.target.value)}
                onKeyDown={e => {
                  if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault();
                    handleSend();
                  }
                }}
                rows={1}
              />
              <button
                className="command-send-btn"
                onClick={handleSend}
                disabled={isProcessing || !commandText.trim()}
              >
                ➔
              </button>
            </div>
            <div style={{ display: 'flex', gap: 6, marginTop: 6, paddingLeft: 2 }}>
              <button
                className="header-btn"
                style={{ fontSize: 11, padding: '3px 10px' }}
                onClick={handleRunAllStages}
                disabled={isProcessing}
              >
                Run All Stages
              </button>
              <button
                className="header-btn"
                style={{ fontSize: 11, padding: '3px 10px' }}
                onClick={() => { setLog([]); setStageLogs({ 1: [], 2: [], 3: [], 4: [], 5: [] }); }}
              >
                Clear Log
              </button>
            </div>
          </div>
        </main>
      </div>

      {/* Activity Log */}
      <div style={{
        height: 80,
        borderTop: '1px solid var(--border-soft)',
        background: '#F0EDE7',
        padding: '8px 20px',
        overflow: 'auto',
        fontFamily: 'var(--font-serif)',
        fontSize: 12,
        lineHeight: 1.6,
        color: 'var(--text-secondary)',
        flexShrink: 0,
      }}>
        {log.length === 0 ? (
          <span style={{ color: 'var(--text-muted)', fontStyle: 'italic' }}>No activity yet. Upload a file and type a command.</span>
        ) : (
          log.map((entry, i) => <div key={i}>{entry}</div>)
        )}
        <div ref={logEndRef} />
      </div>

      {/* Hidden file input */}
      <input
        ref={fileInputRef}
        type="file"
        accept=".csv,.xlsx,.xls,.txt"
        style={{ display: 'none' }}
        onChange={handleFileSelected}
      />

      {/* Settings Modal */}
      {showSettings && (
        <div className="modal-overlay" onClick={() => setShowSettings(false)}>
          <div className="modal" onClick={e => e.stopPropagation()}>
            <div className="modal-head">
              <span className="modal-title">Configuration</span>
              <button className="modal-close" onClick={() => setShowSettings(false)}>✕</button>
            </div>
            <div className="modal-body">
              <div className="modal-field">
                <label>Engine</label>
                <select
                  value={config.provider}
                  onChange={e => setConfig(prev => ({ ...prev, provider: e.target.value }))}
                >
                  <option value="ollama">Local Offline (Ollama)</option>
                  <option value="openai">OpenAI</option>
                  <option value="anthropic">Anthropic</option>
                </select>
              </div>
              <div className="modal-field">
                <label>Model</label>
                <select
                  value={config.model}
                  onChange={e => setConfig(prev => ({ ...prev, model: e.target.value }))}
                >
                  {config.provider === 'ollama' && (
                    <>
                      <option value="tinyllama">TinyLlama (637MB, fast)</option>
                      <option value="gemma2:2b">Gemma 2B (1.6GB, better quality)</option>
                      <option value="gemma2:9b">Gemma 9B (5GB, best quality)</option>
                      <option value="glm-ocr">GLM-OCR (Receipts & Handwriting)</option>
                      <option value="llava:7b">LLaVA 7B (Vision, heavier)</option>
                    </>
                  )}
                  {config.provider === 'openai' && (
                    <>
                      <option value="gpt-4o">GPT-4o</option>
                      <option value="gpt-4o-mini">GPT-4o Mini</option>
                    </>
                  )}
                  {config.provider === 'anthropic' && (
                    <>
                      <option value="claude-3.5-sonnet">Claude 3.5 Sonnet</option>
                    </>
                  )}
                </select>
              </div>
              <div className="modal-field">
                <label>OpenAI API Key</label>
                <input
                  type="password"
                  placeholder="sk-..."
                  value={config.openai_key}
                  onChange={e => setConfig(prev => ({ ...prev, openai_key: e.target.value }))}
                />
              </div>
              <div className="modal-field">
                <label>Anthropic API Key</label>
                <input
                  type="password"
                  placeholder="sk-ant-..."
                  value={config.anthropic_key}
                  onChange={e => setConfig(prev => ({ ...prev, anthropic_key: e.target.value }))}
                />
              </div>
            </div>
            <div className="modal-foot">
              <button className="modal-btn modal-btn-secondary" onClick={() => setShowSettings(false)}>Cancel</button>
              <button className="modal-btn modal-btn-primary" onClick={handleConfigSave}>Save</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
