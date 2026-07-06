import type { HTMLAttributes, ReactNode } from 'react';

type CardProps = HTMLAttributes<HTMLDivElement> & {
  children: ReactNode;
  /** Resalta la tarjeta al pasar el ratón (tarjetas clicables). */
  interactive?: boolean;
};

function cn(...classes: (string | false | undefined)[]): string {
  return classes.filter(Boolean).join(' ');
}

export function Card({ children, interactive, className, ...rest }: CardProps) {
  return (
    <div
      className={cn(
        'rounded-xl border border-slate-200 bg-white shadow-card dark:border-slate-800 dark:bg-slate-900',
        interactive &&
          'transition-all hover:shadow-card-hover hover:border-slate-300 dark:hover:border-slate-700',
        className,
      )}
      {...rest}
    >
      {children}
    </div>
  );
}
