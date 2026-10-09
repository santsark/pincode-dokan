export const EmptyState = ({ icon: Icon, title, body, testId }) => (
  <div data-testid={testId} className="pd-card flex flex-col items-start gap-3 py-10">
    <span className="h-12 w-12 grid place-items-center rounded-2xl bg-[var(--pd-subtle)] text-[var(--pd-brand)]">
      <Icon size={22} />
    </span>
    <p className="font-heading font-semibold text-lg">{title}</p>
    <p className="text-sm text-[var(--pd-text2)] max-w-sm">{body}</p>
  </div>
);
