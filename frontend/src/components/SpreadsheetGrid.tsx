import type { GridPreview } from '../types';

interface SpreadsheetGridProps {
  data: GridPreview | null;
}

export default function SpreadsheetGrid({ data }: SpreadsheetGridProps) {
  if (!data) {
    return (
      <div className="dropzone" style={{ flex: 1 }}>
        <div className="dropzone-inner">
          <div className="dropzone-icon">📄</div>
          <div className="dropzone-text">Upload a .csv or .xlsx file to begin</div>
          <div className="dropzone-hint">or type a command to build from scratch</div>
        </div>
      </div>
    );
  }

  return (
    <>
      <div className="artifact-header">
        <div className="artifact-tab">
          <span>📊</span>
          <span>workspace.xlsx</span>
        </div>
      </div>
      <div className="artifact-title">{data.title}</div>
      <div className="grid-wrapper">
        <table className="grid-table">
          <thead>
            <tr>
              {data.headers.map((h, i) => (
                <th key={i} style={{ width: data.columnWidths?.[i] ? `${data.columnWidths[i]}px` : 'auto' }}>{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {data.rows.map((row, rIdx) => (
              <tr key={rIdx}>
                {row.map((cell, cIdx) => (
                  <td
                    key={cIdx}
                    style={{
                      background: cell.style?.background || undefined,
                      color: cell.style?.color || undefined,
                      fontWeight: cell.style?.fontWeight || undefined,
                      textAlign: cell.style?.align || (cIdx === 0 ? 'center' : undefined) as React.CSSProperties['textAlign'],
                    }}
                  >
                    {cell.value}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
