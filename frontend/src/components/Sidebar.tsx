const STAGES = [
  { num: 1, name: 'Skeleton' },
  { num: 2, name: 'Structure' },
  { num: 3, name: 'Design' },
  { num: 4, name: 'Enrichment' },
  { num: 5, name: 'Export' },
];

interface SidebarProps {
  currentStage: number;
  completedStages: number[];
}

export default function Sidebar({ currentStage, completedStages }: SidebarProps) {
  return (
    <nav className="sidebar">
      <div className="sidebar-label">Pipeline Stages</div>
      {STAGES.map(s => {
        const isActive = currentStage === s.num;
        const isCompleted = completedStages.includes(s.num);
        return (
          <div
            key={s.num}
            className={`sidebar-item ${isActive ? 'active' : ''} ${isCompleted ? 'completed' : ''}`}
          >
            <span className="sidebar-number">
              {isCompleted ? '✓' : s.num}
            </span>
            <span>{s.name}</span>
          </div>
        );
      })}
    </nav>
  );
}
