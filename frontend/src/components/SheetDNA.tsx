import { useState } from 'react';

interface StylePreset {
  id: string;
  name: string;
  palette: string[];
  fontFamily: string;
  headerFill: string;
  zebraTint: string;
  borderStyle: string;
}

interface SheetDNAProps {
  onApplyPreset: (preset: StylePreset) => void;
  onClose: () => void;
}

export default function SheetDNA({ onApplyPreset, onClose: _onClose }: SheetDNAProps) {
  const [selectedImage, setSelectedImage] = useState<string | null>(null);
  const [isProcessing, setIsProcessing] = useState<boolean>(false);
  const [extractedPreset, setExtractedPreset] = useState<StylePreset | null>(null);

  const handleImageUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    const reader = new FileReader();
    reader.onload = () => {
      setSelectedImage(reader.result as string);
      triggerVisionCloner(reader.result as string);
    };
    reader.readAsDataURL(file);
  };

  const triggerVisionCloner = (_base64Image: string) => {
    setIsProcessing(true);
    
    // Simulate Vision processing in sidecar backend
    setTimeout(() => {
      setIsProcessing(false);
      // Construct an extracted McKinsey / Premium theme style preset
      setExtractedPreset({
        id: 'extracted-' + Date.now(),
        name: 'Extracted McKinsey Dashboard',
        palette: ['#0A2540', '#639FAB', '#F0F3F5', '#E3B505'],
        fontFamily: 'Outfit',
        headerFill: '#0A2540',
        zebraTint: '#F0F3F5',
        borderStyle: 'thin gray'
      });
    }, 1800);
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
      <div style={{ borderBottom: '1px solid var(--border)', paddingBottom: '12px' }}>
        <h3 style={{ fontFamily: 'var(--font-display)', fontWeight: 700, fontSize: '18px', color: 'var(--text-primary)' }}>
          🧬 Sheet DNA Style Cloner
        </h3>
        <p style={{ fontSize: '12px', color: 'var(--text-secondary)', marginTop: '4px' }}>
          Upload a spreadsheet screenshot (e.g. from McKinsey, Apple, Bloomberg) to extract styling dna and clone it onto your data.
        </p>
      </div>

      {/* Upload Box */}
      {!selectedImage ? (
        <label style={{
          border: '2px dashed var(--border)',
          borderRadius: 'var(--radius-md)',
          padding: '40px 20px',
          textAlign: 'center',
          cursor: 'pointer',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          gap: '8px',
          background: 'var(--bg-secondary)',
          transition: 'all 0.2s'
        }}>
          <span style={{ fontSize: '32px' }}>📸</span>
          <span style={{ fontSize: '13px', fontWeight: 600 }}>Click to upload spreadsheet image</span>
          <span style={{ fontSize: '11px', color: 'var(--text-muted)' }}>PNG, JPG or WEBP up to 5MB</span>
          <input type="file" accept="image/*" onChange={handleImageUpload} style={{ display: 'none' }} />
        </label>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
          <div style={{ position: 'relative', height: '140px', borderRadius: 'var(--radius-md)', overflow: 'hidden', border: '1px solid var(--border)' }}>
            <img src={selectedImage} alt="Spreadsheet Screenshot Source" style={{ width: '100%', height: '100%', objectFit: 'cover' }} />
            <button onClick={() => { setSelectedImage(null); setExtractedPreset(null); }} style={{
              position: 'absolute',
              top: '8px',
              right: '8px',
              background: 'rgba(26, 26, 24, 0.7)',
              color: '#FFF',
              border: 'none',
              borderRadius: '50%',
              width: '24px',
              height: '24px',
              cursor: 'pointer',
              fontSize: '12px'
            }}>✕</button>
          </div>

          {isProcessing && (
            <div style={{ textAlign: 'center', padding: '20px 0' }}>
              <div className="glow-active" style={{ display: 'inline-block', padding: '8px 16px', background: 'var(--accent-light)', border: '1px solid var(--accent)', color: 'var(--accent)', borderRadius: '20px', fontSize: '12px', fontWeight: 600 }}>
                🧬 Extracting typography, color grids, and spacing proportions...
              </div>
            </div>
          )}

          {extractedPreset && (
            <div className="animate-fade-in" style={{ background: '#F5F5F3', padding: '16px', borderRadius: 'var(--radius-md)', border: '1px solid var(--border)', display: 'flex', flexDirection: 'column', gap: '12px' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <span style={{ fontSize: '13px', fontWeight: 700 }}>{extractedPreset.name}</span>
                <span style={{ fontSize: '10px', background: 'var(--success-light)', color: 'var(--success)', border: '1px solid var(--success)', padding: '2px 8px', borderRadius: '12px', fontWeight: 600 }}>CLONED</span>
              </div>

              {/* Palette view */}
              <div>
                <span style={{ fontSize: '11px', color: 'var(--text-muted)', fontWeight: 600, display: 'block', marginBottom: '6px' }}>EXTRACTED COLOR PALETTE</span>
                <div style={{ display: 'flex', gap: '6px' }}>
                  {extractedPreset.palette.map((col, idx) => (
                    <div key={idx} style={{ display: 'flex', alignItems: 'center', gap: '4px', background: '#FFF', padding: '4px 8px', borderRadius: '4px', border: '1px solid var(--border)', fontSize: '11px' }}>
                      <span style={{ width: '12px', height: '12px', background: col, borderRadius: '50%', border: '1px solid #ECECE9' }}></span>
                      <span>{col}</span>
                    </div>
                  ))}
                </div>
              </div>

              {/* Styling metrics */}
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '8px', fontSize: '11px', color: 'var(--text-secondary)' }}>
                <div>Font Family: <strong>{extractedPreset.fontFamily}</strong></div>
                <div>Header Tone: <strong>{extractedPreset.headerFill}</strong></div>
                <div>Zebra Striping: <strong>{extractedPreset.zebraTint}</strong></div>
                <div>Border Thickness: <strong>{extractedPreset.borderStyle}</strong></div>
              </div>

              <button onClick={() => onApplyPreset(extractedPreset)} style={{
                background: 'var(--accent)',
                color: '#FFF',
                border: 'none',
                padding: '10px',
                borderRadius: 'var(--radius-sm)',
                fontWeight: 600,
                fontSize: '12px',
                cursor: 'pointer',
                transition: 'background 0.2s',
                marginTop: '6px'
              }}>
                Apply Style DNA to Current Sheet
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
