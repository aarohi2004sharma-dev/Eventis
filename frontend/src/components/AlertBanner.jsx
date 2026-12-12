const VARIANT_CLASSES = {
  error: "border-coral bg-coral/10 text-coral",
  success: "border-mint bg-mint/25 text-ink",
  warning: "border-yellow bg-butter/60 text-ink",
};

export default function AlertBanner({
  id,
  variant = "error",
  children,
  action = null,
  className = "",
}) {
  if (!children) {
    return null;
  }

  const role = variant === "error" ? "alert" : "status";
  const variantClass = VARIANT_CLASSES[variant] ?? VARIANT_CLASSES.error;

  return (
    <div
      id={id}
      role={role}
      className={`flex flex-wrap items-center justify-between gap-3 rounded-xl border px-4 py-3 text-sm font-medium ${variantClass} ${className}`.trim()}
    >
      <div>{children}</div>
      {action}
    </div>
  );
}
