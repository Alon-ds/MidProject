import { he } from "../i18n/he";
import type { VehicleType } from "../types";

export interface VehicleTypeSelectProps {
  value: VehicleType;
  onChange: (v: VehicleType) => void;
}

const OPTIONS: { type: VehicleType; emoji: string; label: string }[] = [
  { type: "car", emoji: "\u{1F697}", label: he.vehicleType.car },
  { type: "motorcycle", emoji: "\u{1F3CD}️", label: he.vehicleType.motorcycle },
  { type: "suv", emoji: "\u{1F699}", label: he.vehicleType.suv },
  { type: "truck", emoji: "\u{1F69A}", label: he.vehicleType.truck },
];

// Four-way toggle for the vehicle type. Exactly one button is pressed at a time.
export function VehicleTypeSelect({ value, onChange }: VehicleTypeSelectProps) {
  return (
    <fieldset className="vehicle-type-select">
      <legend>{he.vehicleType.label}</legend>
      {OPTIONS.map((option) => (
        <button
          key={option.type}
          type="button"
          aria-pressed={value === option.type}
          onClick={() => onChange(option.type)}
        >
          <span>{option.emoji}</span> <span>{option.label}</span>
        </button>
      ))}
    </fieldset>
  );
}
