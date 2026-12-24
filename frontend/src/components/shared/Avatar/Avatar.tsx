import { getInitials } from "../../../utils/cricket";
import styles from "./Avatar.module.css";

export interface AvatarProps {
  name: string;
  src?: string | null;
  size?: "sm" | "md";
}

export function Avatar({ name, src, size = "sm" }: AvatarProps) {
  const sizeCls = size === "md" ? styles.md : styles.sm;
  if (src) {
    return <img src={src} alt="" className={`${styles.img} ${sizeCls}`} />;
  }
  return (
    <span className={`${styles.initials} ${sizeCls}`} aria-hidden="true">
      {getInitials(name)}
    </span>
  );
}
