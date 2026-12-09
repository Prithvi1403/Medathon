import React from "react";

type ButtonVariant = "primary" | "secondary" | "ghost" | "danger" | "success";
type ButtonSize = "sm" | "md" | "lg";

interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
}

const variantClasses: Record<ButtonVariant, string> = {
  primary:
    "bg-clinical-cyan/15 text-clinical-cyan border border-clinical-cyan/40 hover:bg-clinical-cyan/25",
  secondary:
    "bg-clinical-elevated text-clinical-text border border-clinical-borderStrong hover:bg-clinical-border",
  ghost:
    "bg-transparent text-clinical-muted border border-transparent hover:text-clinical-text hover:bg-clinical-elevated",
  danger:
    "bg-clinical-danger/15 text-clinical-danger border border-clinical-danger/40 hover:bg-clinical-danger/25",
  success:
    "bg-clinical-success/15 text-clinical-success border border-clinical-success/40 hover:bg-clinical-success/25",
};

const sizeClasses: Record<ButtonSize, string> = {
  sm: "px-2.5 py-1 text-xs",
  md: "px-3.5 py-1.5 text-sm",
  lg: "px-4 py-2 text-sm",
};

export const Button: React.FC<ButtonProps> = ({
  variant = "secondary",
  size = "md",
  className = "",
  disabled,
  children,
  ...rest
}) => {
  return (
    <button
      disabled={disabled}
      className={`inline-flex items-center justify-center gap-2 rounded font-medium transition-colors focus:outline-none focus:ring-1 focus:ring-clinical-cyan disabled:opacity-45 disabled:cursor-not-allowed ${variantClasses[variant]} ${sizeClasses[size]} ${className}`}
      {...rest}
    >
      {children}
    </button>
  );
};
