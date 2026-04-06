import type { ButtonHTMLAttributes } from "react";

export function Button(props: ButtonHTMLAttributes<HTMLButtonElement>) {
  return <button type="button" className="sketch-box bg-accent-sky px-4 py-2 font-body" {...props} />;
}
