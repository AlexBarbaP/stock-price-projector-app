/** Today as a date input's value ("2026-11-21", the owner's local day); the owner corrects it. */
export function todayInput(): string {
  const d = new Date();
  const two = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())}`;
}
