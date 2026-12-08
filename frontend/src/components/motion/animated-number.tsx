/*
 * Adapted from Motion Primitives by ibelick (https://motion-primitives.com),
 * fetched fresh 2026-12-08 from github.com/ibelick/motion-primitives.
 * MIT License — Copyright (c) ibelick. Adaptations: counts up from 0 on
 * mount (upstream starts at the value), decimals/suffix props, and
 * prefers-reduced-motion jumps straight to the final number.
 */
import { cn } from '../../lib/utils';
import { m, useReducedMotion, useSpring, useTransform } from 'motion/react';
import type { SpringOptions } from 'motion/react';
import { useEffect } from 'react';

export type AnimatedNumberProps = {
  value: number;
  decimals?: number;
  suffix?: string;
  className?: string;
  springOptions?: SpringOptions;
};

export function AnimatedNumber({
  value,
  decimals = 0,
  suffix = '',
  className,
  springOptions = { stiffness: 90, damping: 20, mass: 0.6 },
}: AnimatedNumberProps) {
  const reduceMotion = useReducedMotion();
  const spring = useSpring(0, springOptions);
  const display = useTransform(
    spring,
    (current) => `${current.toFixed(decimals)}${suffix}`,
  );

  useEffect(() => {
    if (reduceMotion) spring.jump(value);
    else spring.set(value);
  }, [spring, value, reduceMotion]);

  return (
    <m.span className={cn('tabular-nums', className)}>{display}</m.span>
  );
}
