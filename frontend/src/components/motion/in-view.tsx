/*
 * Adapted from Motion Primitives by ibelick (https://motion-primitives.com),
 * fetched fresh 2026-12-08 from github.com/ibelick/motion-primitives.
 * MIT License — Copyright (c) ibelick. Adaptations noted in the report:
 * import paths, reduced-motion handling, palette/props tuning.
 */
import { useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { m, useInView } from 'motion/react';
import type { Transition, UseInViewOptions, Variant } from 'motion/react';

export type InViewProps = {
  children: ReactNode;
  variants?: {
    hidden: Variant;
    visible: Variant;
  };
  transition?: Transition;
  viewOptions?: UseInViewOptions;
  as?: React.ElementType;
  once?: boolean
};

const defaultVariants = {
  hidden: { opacity: 0 },
  visible: { opacity: 1 },
};

export function InView({
  children,
  variants = defaultVariants,
  transition,
  viewOptions,
  as = 'div',
  once
}: InViewProps) {
  const ref = useRef(null);
  const isInView = useInView(ref, viewOptions);

  const [isViewed, setIsViewed] = useState(false)

  const MotionComponent = m[as as keyof typeof m] as typeof as;

  return (
    <MotionComponent
      ref={ref}
      initial='hidden'
      onAnimationComplete={() => {
        if (once) setIsViewed(true)
      }}
      animate={(isInView || isViewed) ? "visible" : "hidden"}

      variants={variants}
      transition={transition}
    >
      {children}
    </MotionComponent>
  );
}
