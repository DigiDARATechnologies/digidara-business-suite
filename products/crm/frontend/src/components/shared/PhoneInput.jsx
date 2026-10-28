import { useEffect, useId, useRef, useState } from "react";
import { parsePhoneNumberFromString } from "libphonenumber-js/min";

const countries = [
  { code: "+91", label: "India", nationalMax: 10 },
  { code: "+1", label: "United States / Canada", nationalMax: 10 },
  { code: "+44", label: "United Kingdom", nationalMax: 10 },
  { code: "+971", label: "United Arab Emirates", nationalMax: 9 },
  { code: "+65", label: "Singapore", nationalMax: 8 },
  { code: "+61", label: "Australia", nationalMax: 9 },
  { code: "+966", label: "Saudi Arabia", nationalMax: 9 },
  { code: "+974", label: "Qatar", nationalMax: 8 },
  { code: "+968", label: "Oman", nationalMax: 8 },
  { code: "+965", label: "Kuwait", nationalMax: 8 },
  { code: "+973", label: "Bahrain", nationalMax: 8 },
  { code: "+60", label: "Malaysia", nationalMax: 10 },
  { code: "+94", label: "Sri Lanka", nationalMax: 9 },
  { code: "+880", label: "Bangladesh", nationalMax: 10 },
  { code: "+977", label: "Nepal", nationalMax: 10 },
  { code: "+92", label: "Pakistan", nationalMax: 10 },
  { code: "+49", label: "Germany", nationalMax: 11 },
  { code: "+33", label: "France", nationalMax: 9 },
  { code: "+39", label: "Italy", nationalMax: 12 },
  { code: "+34", label: "Spain", nationalMax: 9 },
  { code: "+31", label: "Netherlands", nationalMax: 9 },
  { code: "+353", label: "Ireland", nationalMax: 9 },
  { code: "+64", label: "New Zealand", nationalMax: 10 },
  { code: "+27", label: "South Africa", nationalMax: 9 },
  { code: "+234", label: "Nigeria", nationalMax: 10 },
  { code: "+254", label: "Kenya", nationalMax: 9 },
];

const codesByLength = [...countries].sort((a, b) => b.code.length - a.code.length);

function phoneParts(value) {
  const raw = String(value || "").trim();
  const digits = raw.replace(/\D/g, "");
  const explicitCountryCode = raw.startsWith("+") || digits.length > 10;
  const country = explicitCountryCode
    ? codesByLength.find((item) => digits.startsWith(item.code.slice(1)))
    : null;
  const code = country?.code || "+91";
  return { code, local: country ? digits.slice(code.length - 1) : digits };
}

export default function PhoneInput({ value, onChange, required = false, placeholder = "Phone number", id, name, className = "", autoComplete = "tel" }) {
  const parsed = phoneParts(value);
  const [code, setCode] = useState(parsed.code);
  const [touched, setTouched] = useState(false);
  const generatedId = useId();
  const inputRef = useRef(null);
  const local = parsed.local;
  const selectedCountry = countries.find((country) => country.code === code);
  const phoneNumber = local ? parsePhoneNumberFromString(`${code}${local}`) : null;
  const isValid = !local || Boolean(phoneNumber?.isValid());
  const validationMessage = code === "+91"
    ? "Enter a valid 10-digit phone number."
    : `Enter a valid phone number for ${selectedCountry?.label || "the selected country"}.`;
  const inputId = id || `phone-${generatedId.replace(/:/g, "")}`;
  const errorId = `${inputId}-error`;

  useEffect(() => {
    const raw = String(value || "").trim();
    const digits = raw.replace(/\D/g, "");
    if (raw.startsWith("+") || digits.length > 10) setCode(phoneParts(value).code);
  }, [value]);

  useEffect(() => {
    inputRef.current?.setCustomValidity(
      local && !isValid ? validationMessage : "",
    );
  }, [isValid, local, validationMessage]);

  const update = (nextCode, nextLocal) => {
    const nationalMax = countries.find((country) => country.code === nextCode)?.nationalMax || 15 - nextCode.length + 1;
    const digits = String(nextLocal || "").replace(/\D/g, "").slice(0, nationalMax);
    onChange(digits ? `${nextCode}${digits}` : "");
  };

  return (
    <div className={`phone-input ${className}`.trim()}>
      <select
        aria-label={`Country code${selectedCountry ? `, ${selectedCountry.label} ${selectedCountry.code}` : ""}`}
        title={selectedCountry ? `${selectedCountry.label} (${selectedCountry.code})` : "Country code"}
        value={code}
        onChange={(event) => {
          setCode(event.target.value);
          update(event.target.value, local);
        }}
      >
        {countries.map((country) => <option value={country.code} key={`${country.label}-${country.code}`}>{country.code}</option>)}
      </select>
      <input
        ref={inputRef}
        id={inputId}
        name={name}
        type="tel"
        inputMode="numeric"
        autoComplete={autoComplete}
        value={local}
        onChange={(event) => update(code, event.target.value)}
        onBlur={() => setTouched(true)}
        onInvalid={() => setTouched(true)}
        placeholder={placeholder}
        required={required}
        maxLength={selectedCountry?.nationalMax || 15}
        aria-invalid={Boolean(local && !isValid)}
        aria-describedby={touched && local && !isValid ? errorId : undefined}
      />
      {touched && local && !isValid && <span className="phone-input-error" id={errorId} role="alert">{validationMessage}</span>}
    </div>
  );
}
