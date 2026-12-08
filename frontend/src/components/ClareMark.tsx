import React from 'react';

/** Interlocking open links form a compact CC monogram. */
export default function ClareMark(props: React.SVGProps<SVGSVGElement>) {
  return (
    <svg width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true" {...props}>
      <path
        d="M14.5 5.5H9a5.5 5.5 0 0 0 0 11h1.5M9.5 18.5H15a5.5 5.5 0 0 0 0-11h-1.5"
        stroke="currentColor"
        strokeWidth="2.4"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}
