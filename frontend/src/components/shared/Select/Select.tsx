import {
  useEffect,
  useId,
  useLayoutEffect,
  useRef,
  useState,
  type CSSProperties,
  type KeyboardEvent,
  type ReactNode,
} from "react";
import { Check, ChevronDown } from "lucide-react";
import styles from "./Select.module.css";

export interface SelectOption {
  value: string;
  label: string;
}

export interface SelectProps {
  value: string;
  options: SelectOption[];
  onChange: (value: string) => void;
  ariaLabel: string;
  align?: "left" | "right";
  variant?: "surface" | "topbar";
  leadingIcon?: ReactNode;
  className?: string;
}

/** Anchored accessible dropdown that always opens directly beneath its trigger, even on mobile viewports. */
export function Select({
  value,
  options,
  onChange,
  ariaLabel,
  align = "right",
  variant = "surface",
  leadingIcon,
  className = "",
}: SelectProps) {
  const [open, setOpen] = useState(false);
  const [menuStyle, setMenuStyle] = useState<CSSProperties | undefined>(undefined);
  const [activeIdx, setActiveIdx] = useState(() =>
    Math.max(
      0,
      options.findIndex((o) => o.value === value),
    ),
  );
  const rootRef = useRef<HTMLDivElement | null>(null);
  const triggerRef = useRef<HTMLButtonElement | null>(null);
  const listboxId = useId();

  const selected = options.find((o) => o.value === value) ?? options[0];

  useLayoutEffect(() => {
    if (!open || !triggerRef.current) {
      setMenuStyle(undefined);
      return;
    }
    const updatePos = () => {
      const el = triggerRef.current;
      if (!el) return;
      const rect = el.getBoundingClientRect();
      if (rect.width === 0 && rect.height === 0) return;

      const vw = window.innerWidth;
      const vh = window.innerHeight;
      const menuMaxH = 240;
      const openAbove = rect.bottom + menuMaxH + 8 > vh && rect.top > menuMaxH;
      const top = openAbove ? Math.max(8, rect.top - menuMaxH - 4) : rect.bottom + 4;
      const minW = Math.max(rect.width, 140);
      const maxW = Math.min(260, vw - 16);

      if (align === "right") {
        const right = Math.max(8, Math.min(vw - rect.right, vw - minW - 8));
        setMenuStyle({
          position: "fixed",
          top,
          right,
          minWidth: minW,
          maxWidth: maxW,
        });
      } else {
        const left = Math.max(8, Math.min(rect.left, vw - minW - 8));
        setMenuStyle({
          position: "fixed",
          top,
          left,
          minWidth: minW,
          maxWidth: maxW,
        });
      }
    };

    updatePos();
    window.addEventListener("resize", updatePos);
    window.addEventListener("scroll", updatePos, true);
    return () => {
      window.removeEventListener("resize", updatePos);
      window.removeEventListener("scroll", updatePos, true);
    };
  }, [open, align]);

  useEffect(() => {
    if (!open) return;
    const onDocMouseDown = (e: MouseEvent) => {
      if (rootRef.current && !rootRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", onDocMouseDown);
    return () => document.removeEventListener("mousedown", onDocMouseDown);
  }, [open]);

  const handleToggle = () => {
    if (!open) {
      const idx = options.findIndex((o) => o.value === value);
      setActiveIdx(idx >= 0 ? idx : 0);
    }
    setOpen((prev) => !prev);
  };

  const handleSelect = (optValue: string) => {
    onChange(optValue);
    setOpen(false);
  };

  const handleKeyDown = (e: KeyboardEvent<HTMLButtonElement>) => {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      if (!open) {
        setOpen(true);
      } else {
        setActiveIdx((i) => Math.min(options.length - 1, i + 1));
      }
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      if (!open) {
        setOpen(true);
      } else {
        setActiveIdx((i) => Math.max(0, i - 1));
      }
    } else if (e.key === "Enter" || e.key === " ") {
      if (open) {
        e.preventDefault();
        const opt = options[activeIdx];
        if (opt) handleSelect(opt.value);
      }
    } else if (e.key === "Escape" && open) {
      e.preventDefault();
      setOpen(false);
    }
  };

  return (
    <div ref={rootRef} className={`${styles.root} ${className}`}>
      <button
        ref={triggerRef}
        type="button"
        role="combobox"
        aria-label={ariaLabel}
        aria-expanded={open}
        aria-controls={listboxId}
        aria-haspopup="listbox"
        className={`${styles.trigger} ${variant === "topbar" ? styles.triggerTopbar : ""}`}
        onClick={handleToggle}
        onKeyDown={handleKeyDown}
      >
        {leadingIcon && <span className={styles.icon}>{leadingIcon}</span>}
        <span className={styles.label}>{selected?.label ?? ""}</span>
        <ChevronDown
          size={14}
          aria-hidden="true"
          className={`${styles.chevron} ${open ? styles.chevronOpen : ""}`}
        />
      </button>

      {open && (
        <ul
          id={listboxId}
          role="listbox"
          aria-label={ariaLabel}
          style={menuStyle}
          className={`${styles.menu} ${align === "left" ? styles.alignLeft : styles.alignRight}`}
        >
          {options.map((opt, idx) => {
            const isSelected = opt.value === value;
            const isActive = idx === activeIdx;
            return (
              <li
                key={opt.value}
                role="option"
                aria-selected={isSelected}
                className={`${styles.option} ${isSelected ? styles.optionSelected : ""} ${
                  isActive ? styles.optionActive : ""
                }`}
                onMouseEnter={() => setActiveIdx(idx)}
                onClick={() => handleSelect(opt.value)}
              >
                <span>{opt.label}</span>
                {isSelected && <Check size={13} aria-hidden="true" className={styles.check} />}
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
