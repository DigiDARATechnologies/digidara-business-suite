import { Briefcase, Building2, GraduationCap, Landmark, Rocket, ShoppingBag, Stethoscope, UtensilsCrossed, type LucideIcon } from "lucide-react";

const MAP: Record<string, LucideIcon> = {
  shop: ShoppingBag, building: Building2, health: Stethoscope, education: GraduationCap,
  rocket: Rocket, briefcase: Briefcase, food: UtensilsCrossed, bank: Landmark,
};

export function UseCaseIcon({ name, size = 24 }: { name: string; size?: number }) {
  const I = MAP[name] ?? Rocket;
  return <I size={size} />;
}
