import * as React from "react";
import { Slot } from "@radix-ui/react-slot";
import { cva, type VariantProps } from "class-variance-authority";
import { twMerge } from "tailwind-merge";
import { clsx } from "clsx";

const styles = cva(
  "inline-flex shrink-0 items-center justify-center gap-2 rounded-lg font-semibold transition-colors disabled:opacity-50 disabled:pointer-events-none focus-visible:ring-2 focus-visible:ring-teal-600",
  {
    variants: {
      variant: {
        default: "bg-[#087d70] text-white hover:bg-[#05675c]",
        outline: "border border-slate-200 bg-white hover:bg-slate-50",
        ghost: "hover:bg-slate-100",
        secondary: "bg-teal-50 text-teal-800 hover:bg-teal-100",
      },
      size: { default: "h-11 px-4", sm: "h-9 px-3 text-sm", icon: "size-10" },
    },
    defaultVariants: { variant: "default", size: "default" },
  },
);
type Props = React.ComponentPropsWithoutRef<"button"> &
  VariantProps<typeof styles> & { asChild?: boolean };
export const Button = React.forwardRef<HTMLButtonElement, Props>(
  ({ asChild, variant, size, className, ...props }, ref) => {
    const Comp = asChild ? Slot : "button";
    return (
      <Comp
        ref={ref}
        className={twMerge(clsx(styles({ variant, size }), className))}
        {...props}
      />
    );
  },
);
Button.displayName = "Button";
