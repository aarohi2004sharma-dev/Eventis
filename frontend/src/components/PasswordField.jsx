import { useState } from "react";

export default function PasswordField({
  id,
  label = "Password",
  autoComplete,
  minLength,
  maxLength,
  placeholder,
  value,
  onChange,
  invalid = false,
  describedBy,
}) {
  const [visible, setVisible] = useState(false);

  return (
    <div>
      <label htmlFor={id} className="block text-sm font-medium text-ink">
        {label}
      </label>
      <div className="relative mt-1.5">
        <input
          id={id}
          type={visible ? "text" : "password"}
          autoComplete={autoComplete}
          required
          minLength={minLength}
          maxLength={maxLength}
          aria-invalid={invalid ? "true" : undefined}
          aria-describedby={describedBy}
          value={value}
          onChange={onChange}
          placeholder={placeholder}
          className="w-full rounded-xl border border-border bg-bg py-2.5 pr-16 pl-3.5 text-sm text-ink transition-colors placeholder:text-muted focus:border-coral focus:bg-surface focus:outline-none aria-[invalid=true]:border-coral"
        />
        <button
          type="button"
          onClick={() => setVisible((prev) => !prev)}
          aria-controls={id}
          aria-label={visible ? "Hide characters" : "Show characters"}
          aria-pressed={visible}
          className="absolute inset-y-1.5 right-1.5 rounded-lg px-2.5 text-xs font-semibold text-muted transition-colors hover:bg-butter/60 hover:text-ink cursor-pointer"
        >
          {visible ? "Hide" : "Show"}
        </button>
      </div>
    </div>
  );
}
