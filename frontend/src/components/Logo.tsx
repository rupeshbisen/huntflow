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
    sm: { width: 32, height: 32 },
    md: { width: 40, height: 40 },
    lg: { width: 48, height: 48 },
  };

  const textSizes = {
    sm: "text-lg",
    md: "text-xl",
    lg: "text-2xl",
  };

  return (
    <div className={`flex items-center gap-3 select-none ${className}`}>
      {/* Brand Logo using logo.png */}
      <Image
        src="/logo.png"
        alt="HuntFlow Logo"
        width={dimensions[size].width}
        height={dimensions[size].height}
        style={{ width: "auto", height: dimensions[size].height }}
        className="object-contain rounded-xl"
        priority
      />

      {/* Brand Wordmark in Bodoni Moda Editorial Luxury */}
      {showText && (
        <span
          className={`font-display font-medium ${textSizes[size]} tracking-tight text-on-surface`}
        >
          HUNT
          <span className="italic font-normal text-primary-container ml-1">
            FLOW
          </span>
        </span>
      )}
    </div>
  );
};
