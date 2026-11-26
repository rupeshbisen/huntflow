"use client";

import React from "react";
import Image from "next/image";

interface LogoProps {
  size?: "sm" | "md" | "lg";
  showText?: boolean;
  className?: string;
}

export const Logo: React.FC<LogoProps> = ({
  size = "md",
  showText = true,
  className = "",
}) => {
  const dimensions = {
    sm: { width: 32, height: 26 },
    md: { width: 38, height: 30 },
    lg: { width: 48, height: 38 },
  };

  const textSizes = {
    sm: "text-base",
    md: "text-lg",
    lg: "text-2xl",
  };

  return (
    <div className={`flex items-center gap-2.5 select-none shrink-0 ${className}`}>
      <div className="p-1.5 rounded-xl bg-surface-container border border-white/10 shadow-sm shadow-black/50 flex items-center justify-center">
        <Image
          src="/logo.png"
          alt="HuntFlow Logo"
          width={dimensions[size].width}
          height={dimensions[size].height}
          className="object-contain"
          priority
        />
      </div>

      {showText && (
        <div className="flex items-center gap-1.5">
          <span
            className={`font-display font-bold ${textSizes[size]} tracking-tight text-on-surface`}
          >
            Hunt
            <span className="bg-gradient-to-r from-[#f5be99] to-[#df8a58] bg-clip-text text-transparent">
              Flow
            </span>
          </span>
          <span className="text-[10px] font-mono font-semibold px-1.5 py-0.5 rounded bg-primary-container/15 text-primary border border-primary/25">
            AI
          </span>
        </div>
      )}
    </div>
  );
};
