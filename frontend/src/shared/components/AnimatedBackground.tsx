"use client";

import * as React from "react";

interface Particle {
  x: number;
  y: number;
  vx: number;
  vy: number;
  radius: number;
  color: string;
  glowColor: string;
  isAccent: boolean;
}

const PARTICLE_PALETTE = [
  {
    color: "rgba(34, 211, 238, 0.88)", // cyan-400
    glow: "rgba(34, 211, 238, 0.65)",
  },
  {
    color: "rgba(56, 189, 248, 0.88)", // sky-400
    glow: "rgba(56, 189, 248, 0.65)",
  },
  {
    color: "rgba(14, 165, 233, 0.85)", // sky-500
    glow: "rgba(14, 165, 233, 0.6)",
  },
  {
    color: "rgba(59, 130, 246, 0.82)", // electric blue-500
    glow: "rgba(59, 130, 246, 0.6)",
  },
] as const;

export function AnimatedBackground(): React.ReactElement {
  const canvasRef = React.useRef<HTMLCanvasElement>(null);

  React.useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const prefersReducedMotion = window.matchMedia(
      "(prefers-reduced-motion: reduce)",
    ).matches;
    const isFinePointer = window.matchMedia("(pointer: fine)").matches;

    let width = 0;
    let height = 0;
    let dpr = 1;
    let animationFrameId = 0;
    let particles: Particle[] = [];

    const pointer = { x: -9999, y: -9999, active: false };

    const initParticles = (): void => {
      const count = width >= 1024 ? 64 : width >= 640 ? 42 : 26;
      particles = Array.from({ length: count }, (_, idx) => {
        const swatch = PARTICLE_PALETTE[idx % PARTICLE_PALETTE.length];
        const isAccent = idx % 9 === 0;
        return {
          x: Math.random() * width,
          y: Math.random() * height,
          vx: (Math.random() - 0.5) * 0.28,
          vy: (Math.random() - 0.5) * 0.28,
          radius: isAccent
            ? 4.0 + Math.random() * 1.0
            : 2.0 + Math.random() * 1.1,
          color: swatch.color,
          glowColor: swatch.glow,
          isAccent,
        };
      });
    };

    const resize = (): void => {
      const parent = canvas.parentElement;
      width = parent ? parent.clientWidth : window.innerWidth;
      height = parent ? parent.clientHeight : window.innerHeight;
      dpr = Math.min(window.devicePixelRatio || 1, 2);

      canvas.width = Math.floor(width * dpr);
      canvas.height = Math.floor(height * dpr);
      canvas.style.width = `${width}px`;
      canvas.style.height = `${height}px`;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

      initParticles();
    };

    const drawFrame = (): void => {
      ctx.clearRect(0, 0, width, height);
      const maxDist = width >= 768 ? 165 : 120;

      // Update positions and draw connecting lines without shadowBlur for performance
      ctx.shadowBlur = 0;
      for (let i = 0; i < particles.length; i += 1) {
        const p = particles[i];

        if (!prefersReducedMotion) {
          p.x += p.vx;
          p.y += p.vy;

          if (p.x < 0 || p.x > width) p.vx *= -1;
          if (p.y < 0 || p.y > height) p.vy *= -1;

          if (isFinePointer && pointer.active) {
            const dx = pointer.x - p.x;
            const dy = pointer.y - p.y;
            const distSq = dx * dx + dy * dy;
            if (distSq > 0 && distSq < 180 * 180) {
              const dist = Math.sqrt(distSq);
              const force = (1 - dist / 180) * 0.015;
              p.x -= (dx / dist) * force * 18;
              p.y -= (dy / dist) * force * 18;
            }
          }
        }

        for (let j = i + 1; j < particles.length; j += 1) {
          const other = particles[j];
          const dx = p.x - other.x;
          const dy = p.y - other.y;
          const dist = Math.sqrt(dx * dx + dy * dy);
          if (dist < maxDist) {
            const alpha = (1 - dist / maxDist) * 0.34;
            ctx.beginPath();
            ctx.moveTo(p.x, p.y);
            ctx.lineTo(other.x, other.y);
            ctx.strokeStyle = `rgba(34, 211, 238, ${alpha.toFixed(3)})`;
            ctx.lineWidth = 1.15;
            ctx.stroke();
          }
        }
      }

      // Draw glowing particles above lines
      for (let i = 0; i < particles.length; i += 1) {
        const p = particles[i];
        ctx.beginPath();
        ctx.arc(p.x, p.y, p.radius, 0, Math.PI * 2);
        ctx.shadowBlur = p.isAccent ? 14 : 9;
        ctx.shadowColor = p.glowColor;
        ctx.fillStyle = p.color;
        ctx.fill();
      }
      ctx.shadowBlur = 0;
    };

    const tick = (): void => {
      drawFrame();
      if (!prefersReducedMotion) {
        animationFrameId = window.requestAnimationFrame(tick);
      }
    };

    const handleMouseMove = (e: MouseEvent): void => {
      const rect = canvas.getBoundingClientRect();
      pointer.x = e.clientX - rect.left;
      pointer.y = e.clientY - rect.top;
      pointer.active = true;
    };

    const handleMouseLeave = (): void => {
      pointer.active = false;
    };

    resize();
    tick();

    window.addEventListener("resize", resize);
    if (isFinePointer && !prefersReducedMotion) {
      window.addEventListener("mousemove", handleMouseMove, { passive: true });
      window.addEventListener("mouseleave", handleMouseLeave);
    }

    return () => {
      if (animationFrameId) {
        window.cancelAnimationFrame(animationFrameId);
      }
      window.removeEventListener("resize", resize);
      window.removeEventListener("mousemove", handleMouseMove);
      window.removeEventListener("mouseleave", handleMouseLeave);
    };
  }, []);

  return (
    <div
      aria-hidden="true"
      className="pointer-events-none absolute inset-0 z-0 overflow-hidden select-none"
    >
      {/* Subtle ambient radial glows */}
      <div className="absolute -top-32 left-1/4 h-96 w-96 rounded-full bg-sky-400/15 blur-3xl dark:bg-sky-500/15" />
      <div className="absolute top-1/3 right-1/5 h-80 w-80 rounded-full bg-cyan-400/15 blur-3xl dark:bg-cyan-500/15" />
      <canvas ref={canvasRef} className="block h-full w-full" />
    </div>
  );
}
