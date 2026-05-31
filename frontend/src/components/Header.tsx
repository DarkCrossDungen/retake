interface HeaderProps {
  fileName: string | null;
  stage: number;
  isProcessing: boolean;
  backendOnline: boolean;
  onUpload: () => void;
  onExport: () => void;
  onSettings: () => void;
}

export default function Header({ fileName, stage, isProcessing, backendOnline, onUpload, onExport, onSettings }: HeaderProps) {
  return (
    <header className="header">
      <div className="header-left">
        <span className="header-logo">SheetAgent</span>
        {fileName && <span className="header-badge">{fileName}</span>}
      </div>
      <div className="header-center">
        <span className="header-stat">
          Stage <strong>{stage}</strong> of 5
        </span>
        <span className="header-stat">
          Status: <strong>{isProcessing ? 'Processing...' : 'Ready'}</strong>
        </span>
        <span className="header-stat">
          <span style={{
            width: 7,
            height: 7,
            borderRadius: '50%',
            background: backendOnline ? '#7FB069' : '#D4CFC8',
            display: 'inline-block',
          }} />
          {backendOnline ? 'Engine Online' : 'Engine Offline'}
        </span>
      </div>
      <div className="header-right">
        <button className="header-btn" onClick={onUpload}>Upload Data</button>
        <button className="header-btn" onClick={onExport}>Export .xlsx</button>
        <button className="header-btn-icon" onClick={onSettings} title="Settings">⚙</button>
      </div>
    </header>
  );
}
