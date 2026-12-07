export function BootScreen({ children, ready, onFinished }) {
  return <div className="boot civic-boot" data-ready={ready} aria-hidden={ready || undefined}
    onAnimationEnd={(event) => {
      if (ready && event.target === event.currentTarget) onFinished();
    }}>
    <div role="status" aria-label="Loading CivicPulse">
      <div className="boot-brand">{children}</div>
      <span className="activity-track" aria-hidden="true" />
    </div>
  </div>;
}

export function Skeleton({ className = '' }) {
  return <span className={`skeleton ${className}`} aria-hidden="true" />;
}

export function LoadingRegion({ label, children }) {
  return <div className="loading-region" role="status" aria-label={label} aria-busy="true">
    <div className="loading-shapes" aria-hidden="true">{children}</div>
  </div>;
}

const rows = [0, 1, 2];

export function ComplaintListSkeleton({ table, worker, admin, selection }) {
  const columns = admin ? 6 : selection ? 6 : 5;
  return <LoadingRegion label={worker ? 'Loading assigned tasks' : 'Loading complaints'}>
    {table && <div className="data-table-wrap"><table className="data-table skeleton-table">
      <thead><tr>{Array.from({ length: columns }, (_, index) => <th key={index}>
        <Skeleton className="skeleton-line" />
      </th>)}</tr></thead>
      <tbody>{rows.map((row) => <tr key={row}>
        {Array.from({ length: columns }, (_, cell) => <td key={cell}>
          <div className="skeleton-table-cell">
            {cell === (admin || selection ? 1 : 0) && <Skeleton className="report-thumb" />}
            <Skeleton className="skeleton-line" />
          </div>
        </td>)}
      </tr>)}</tbody>
    </table></div>}
    <div className={`report-cards ${table ? 'tablet-cards' : ''}`}>
      {rows.map((row) => <div key={row} className={`card mini-report ${worker ? 'task-card' : ''}`}>
        <div className="mini-report-link">
          <Skeleton className="report-thumb" />
          <span className="mini-report-info"><Skeleton className="skeleton-line" />
            <Skeleton className="skeleton-line medium" /><Skeleton className="skeleton-line short" /></span>
          <span className="mini-chips"><Skeleton className="skeleton-chip" /><Skeleton className="skeleton-chip" /></span>
        </div>
        {worker && <div className="task-card-actions"><Skeleton className="skeleton-action" /><Skeleton className="skeleton-action" /></div>}
      </div>)}
    </div>
  </LoadingRegion>;
}

export function ComplaintDetailSkeleton({ admin }) {
  return <LoadingRegion label="Loading complaint details">
    <div className={admin ? 'review-columns' : 'detail-stack'}>
      <section className="card form-card">
        <Skeleton className="skeleton-line heading" />
        <Skeleton className="skeleton-line" />
        <Skeleton className="skeleton-line medium" />
        <div className="metadata">{rows.map((row) => <div key={row}>
          <Skeleton className="skeleton-line short" /><Skeleton className="skeleton-line medium" />
        </div>)}</div>
        {admin && <div className="split photos"><Skeleton className="photo-placeholder" /><Skeleton className="photo-placeholder" /></div>}
      </section>
      {admin && <section className="card form-card skeleton-timeline">
        <Skeleton className="skeleton-line heading" />
        {rows.map((row) => <Skeleton key={row} className="skeleton-line medium" />)}
      </section>}
      {!admin && <div className="split">
        <section className="card form-card"><Skeleton className="skeleton-line heading" />
          <div className="split photos"><Skeleton className="photo-placeholder" /><Skeleton className="photo-placeholder" /></div></section>
        <section className="card form-card"><Skeleton className="skeleton-line heading" /><Skeleton className="map" /></section>
      </div>}
    </div>
  </LoadingRegion>;
}

export function ProfileSkeleton() {
  return <LoadingRegion label="Loading department">
    <Skeleton className="skeleton-line profile-line" />
  </LoadingRegion>;
}

export function ReportFormSkeleton() {
  return <LoadingRegion label="Loading report form">
    <div className="report-form civic-report-form">
      <section className="card form-card civic-fields">
        {[0, 1, 2, 3, 4].map((row) => <div key={row}>
          <Skeleton className="skeleton-line short" /><Skeleton className="skeleton-field" />
        </div>)}
      </section>
      <section className="card form-card civic-upload"><Skeleton className="skeleton-line heading" />
        <Skeleton className="skeleton-line medium" /><Skeleton className="upload-zone" /></section>
    </div>
  </LoadingRegion>;
}
