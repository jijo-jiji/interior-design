import React, { useEffect, useRef, useState } from 'react';
import { Menu } from 'lucide-react';
import type { Me } from '../useMe';

/** The menu at the top right, the same in every part of Static Trace: who is logged
 *  in, the other parts, Credits (the owner), Feedback and Log out. */
export const TopMenu: React.FC<{ me: Me | null }> = ({ me }) => {
  const [open, setOpen] = useState(false);
  const buttonRef = useRef<HTMLButtonElement>(null);
  const panelRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    panelRef.current?.querySelector<HTMLElement>('a, button')?.focus();
    const onPointer = (e: MouseEvent) => {
      if (!panelRef.current?.contains(e.target as Node) && !buttonRef.current?.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setOpen(false);
        buttonRef.current?.focus();
      }
    };
    document.addEventListener('mousedown', onPointer);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('mousedown', onPointer);
      document.removeEventListener('keydown', onKey);
    };
  }, [open]);

  const logOut = async () => {
    await fetch('/api/visualize/auth/logout', { method: 'POST' });
    window.location.assign('/visualize/login.html');
  };

  const item =
    'flex min-h-10 w-full cursor-pointer items-center rounded-lg px-3 text-left text-sm font-semibold text-ink hover:bg-[#F7F3ED] focus:outline-none focus-visible:bg-[#F7F3ED]';
  const who = [me?.name || me?.email, me?.company_name].filter(Boolean).join(' · ');

  return (
    <div className="relative">
      <button
        ref={buttonRef}
        type="button"
        aria-haspopup="true"
        aria-expanded={open}
        aria-label="Menu"
        title="Menu"
        onClick={() => setOpen((v) => !v)}
        className="flex h-10 w-10 cursor-pointer items-center justify-center rounded-xl border border-line bg-surface text-ink transition-colors hover:border-line-strong hover:bg-surface-muted"
      >
        <Menu className="h-[18px] w-[18px]" aria-hidden />
      </button>
      {open && (
        <div
          ref={panelRef}
          className="absolute top-full right-0 z-50 mt-2 w-64 max-w-[calc(100vw-2rem)] rounded-xl border border-line bg-surface p-1.5 shadow-lg"
          onClick={(e) => {
            if ((e.target as HTMLElement).closest('a, button')) setOpen(false);
          }}
        >
          {me?.auth && who && (
            <p className="mb-1 border-b border-line px-3 pt-2 pb-2.5 text-xs break-words text-ink-muted">{who}</p>
          )}
          {me?.everywhere && (
            <a href="/" className={item}>
              Front page
            </a>
          )}
          <a href="/sales/" className={item}>
            Sales app
          </a>
          <a href="/visualize/" className={item}>
            AI pictures
          </a>
          <span aria-current="page" className={`${item} cursor-default bg-[#F7F3ED]`}>
            Studio
            <span className="ml-auto h-2 w-2 rounded-full bg-sage" aria-hidden />
          </span>
          {me?.owner && (
            <a href="/visualize/credits.html" className={item}>
              Credits
            </a>
          )}
          <a href="/visualize/?feedback=1" className={item}>
            Feedback
          </a>
          {me?.auth && (
            <button type="button" onClick={logOut} className={item}>
              Log out
            </button>
          )}
        </div>
      )}
    </div>
  );
};
