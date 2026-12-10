import React from "react";

type ButtonVariant = "primary" | "secondary" | "ghost" | "danger" | "success";
type ButtonSize = "sm" | "md" | "lg";

interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
}

const variantClasses: Record<ButtonVariant, string> = {
  primary:
    "bg-[#0071e3] text-white border border-[#0071e3] hover:bg-[#0077ed]",
  secondary:
    "bg-clinical-panel text-clinical-cyan border border-clinical-borderStrong hover:bg-clinical-cyan/10",
  ghost:
    "bg-transparent text-clinical-muted border border-transparent hover:text-clinical-text hover:bg-clinical-panel",
  danger:
    "bg-clinical-danger/10 text-clinical-danger border border-clinical-danger/30 hover:bg-clinical-danger/20",
  success:
    "bg-clinical-success/10 text-clinical-success border border-clinical-success/30 hover:bg-clinical-success/20",
};

const sizeClasses: Record<ButtonSize, string> = {
  sm: "px-3.5 py-1.5 text-[13px]",
  md: "px-5 py-2 text-[14.5px]",
  lg: "px-6 py-2.5 text-[15.5px]",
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
      className={`inline-flex items-center justify-center gap-2 rounded-full font-medium transition-all focus:outline-none focus:ring-2 focus:ring-clinical-cyan/40 disabled:cursor-not-allowed disabled:opacity-45 ${variantClasses[variant]} ${sizeClasses[size]} ${className}`}
      {...rest}
    >
      {children}
    </button>
  );
};
