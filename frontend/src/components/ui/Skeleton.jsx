import React from 'react';

export function Skeleton({ className = '' }) {
  return <div aria-hidden="true" className={`animate-pulse bg-surface-muted ${className}`} />;
}

export function SkeletonRows({ rows = 5, className = '' }) {
  return (
    <div className={`space-y-3 ${className}`} role="status" aria-label="Loading content">
      {Array.from({ length: rows }).map((_, idx) => (
        <Skeleton key={idx} className="h-12 w-full" />
      ))}
    </div>
  );
}
