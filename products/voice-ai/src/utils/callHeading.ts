export function inboundCallerLabel(direction: string | null | undefined, phone: string | null | undefined, fallback: string): string {
  return direction === "inbound" ? phone?.trim() || fallback : fallback;
}

export function callHeading(
  call: { id: number; call_direction?: string | null },
  customer?: { name?: string | null; phone?: string | null },
): string {
  const phone = customer?.phone?.trim();
  const name = customer?.name?.trim();
  if (call.call_direction === "inbound") {
    return phone ? `Incoming call from ${phone}` : `Incoming call #${call.id}`;
  }
  if (call.call_direction === "outbound") {
    const contact = [name, phone].filter(Boolean).join(" · ");
    return contact ? `Outgoing call to ${contact}` : `Outgoing call #${call.id}`;
  }
  return `Call #${call.id}`;
}
