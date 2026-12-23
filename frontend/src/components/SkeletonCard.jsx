import React from 'react';

export function SkeletonCard({ lines = 3, hasTitle = true }) {
  return (
    <div className="bg-white rounded-2xl p-4 border border-[#EBE7DF] shadow-sm animate-pulse space-y-3">
      {hasTitle && (
        <div className="flex items-center justify-between">
          <div className="h-3.5 bg-[#EBE7DF] rounded-full w-1/3"></div>
          <div className="h-3 bg-[#F3EFE6] rounded-full w-16"></div>
        </div>
      )}
      <div className="space-y-2 pt-1">
        {Array.from({ length: lines }).map((_, i) => (
          <div
            key={i}
            className="h-2.5 bg-[#F3EFE6] rounded-full"
            style={{ width: `${85 - (i * 12) % 35}%` }}
          ></div>
        ))}
      </div>
    </div>
  );
}

export function SkeletonMetrics() {
  return (
    <div className="grid grid-cols-3 gap-2">
      {Array.from({ length: 3 }).map((_, i) => (
        <div key={i} className="bg-[#FAF8F4] border border-[#EBE7DF] rounded-2xl p-3 shadow-sm animate-pulse space-y-2">
          <div className="h-2 bg-[#EBE7DF] rounded-full w-3/4"></div>
          <div className="h-4 bg-[#EBE7DF] rounded-full w-1/2"></div>
          <div className="h-2 bg-[#F3EFE6] rounded-full w-2/3"></div>
        </div>
      ))}
    </div>
  );
}
