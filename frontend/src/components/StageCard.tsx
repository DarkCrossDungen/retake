interface StageCardProps {
  num: number;
  name: string;
  status: 'idle' | 'active' | 'done';
  log: string[];
  onApprove?: () => void;
  onReject?: () => void;
}

const STATUS_LABEL: Record<string, string> = {
  idle: 'Idle',
  active: 'Running',
  done: 'Complete',
};

export default function StageCard({ num, name, status, log, onApprove, onReject }: StageCardProps) {
  return (
    <div className={`agent-card ${status === 'active' ? 'active' : ''} ${status === 'done' ? 'completed' : ''}`}>
      <div className="agent-card-head">
        <span className="agent-card-name">
          <span className="sidebar-number" style={{
            background: status === 'done' ? '#7FB069' : status === 'active' ? 'var(--text-primary)' : 'var(--border-soft)',
            color: status !== 'idle' ? 'white' : 'var(--text-muted)',
            width: 18,
            height: 18,
            borderRadius: '50%',
            fontSize: 10,
            fontWeight: 600,
            display: 'inline-flex',
            alignItems: 'center',
            justifyContent: 'center',
          }}>
            {status === 'done' ? '✓' : num}
          </span>
          {name}
        </span>
        <span className={`agent-card-status ${status}`}>{STATUS_LABEL[status]}</span>
      </div>
      <div className="agent-card-log">
        {log.length === 0 && status === 'idle' && (
          <span style={{ color: 'var(--text-muted)', fontFamily: 'var(--font-sans)', fontSize: 11 }}>
            Waiting...
          </span>
        )}
        {log.length === 0 && status === 'active' && (
          <span style={{ color: 'var(--text-accent)', fontFamily: 'var(--font-sans)', fontSize: 11 }}>
            Processing...
          </span>
        )}
        {log.map((entry, i) => (
          <p key={i} className="log-entry">{entry}</p>
        ))}
      </div>
      {status === 'active' && (
        <div className="agent-card-actions">
          {onReject && (
            <button className="agent-card-btn" onClick={onReject}>Revise</button>
          )}
          {onApprove && (
            <button className="agent-card-btn primary" onClick={onApprove}>Approve</button>
          )}
        </div>
      )}
    </div>
  );
}
