/** The product mark: a signal line inside its normal band. */
export function Mark({ size = 28 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden="true" focusable="false">
      <rect width="32" height="32" rx="6" fill="#2A343D" />
      <rect x="5" y="11" width="22" height="10" rx="2" fill="#C9D2DA" opacity=".28" />
      <path d="M5 17h7l3-3 3.5 4.5 3-2.5H27" fill="none" stroke="#fff" strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" />
    </svg>
  );
}
