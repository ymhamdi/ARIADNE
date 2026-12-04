import React from "react";

interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "primary" | "secondary" | "danger" | "ghost";
  size?: "sm" | "md";
}

export function Button({
  variant = "primary",
  size = "md",
  className = "",
  children,
  ...props
}: ButtonProps) {
  const base =
    "inline-flex items-center justify-center rounded-lg font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500/60 focus-visible:ring-offset-2 focus-visible:ring-offset-[#F5F2EC] disabled:cursor-not-allowed";
  const variants = {
    primary:
      "bg-brand-600 text-white hover:bg-brand-700 disabled:bg-stone-200 disabled:text-stone-500",
    secondary:
      "border border-stone-300 bg-white text-stone-800 hover:bg-stone-50 disabled:border-stone-200 disabled:bg-stone-50 disabled:text-stone-400",
    danger: "bg-rose-600 text-white hover:bg-rose-700 disabled:bg-rose-200 disabled:text-rose-800",
    ghost: "text-stone-700 hover:bg-stone-900/5 disabled:text-stone-400",
  };
  const sizes = {
    sm: "px-3 py-1.5 text-sm",
    md: "px-4 py-2 text-sm",
  };
  return (
    <button
      className={`${base} ${variants[variant]} ${sizes[size]} ${className}`}
      {...props}
    >
      {children}
    </button>
  );
}
