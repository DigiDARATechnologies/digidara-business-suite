const countries = [
  { code: "+91", label: "India" },
  { code: "+1", label: "United States / Canada" },
  { code: "+44", label: "United Kingdom" },
  { code: "+971", label: "United Arab Emirates" },
  { code: "+65", label: "Singapore" },
  { code: "+61", label: "Australia" },
  { code: "+966", label: "Saudi Arabia" },
  { code: "+974", label: "Qatar" },
  { code: "+968", label: "Oman" },
  { code: "+965", label: "Kuwait" },
  { code: "+973", label: "Bahrain" },
  { code: "+60", label: "Malaysia" },
  { code: "+94", label: "Sri Lanka" },
  { code: "+880", label: "Bangladesh" },
  { code: "+977", label: "Nepal" },
  { code: "+92", label: "Pakistan" },
  { code: "+49", label: "Germany" },
  { code: "+33", label: "France" },
  { code: "+39", label: "Italy" },
  { code: "+34", label: "Spain" },
  { code: "+31", label: "Netherlands" },
  { code: "+353", label: "Ireland" },
  { code: "+64", label: "New Zealand" },
  { code: "+27", label: "South Africa" },
  { code: "+234", label: "Nigeria" },
  { code: "+254", label: "Kenya" },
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
  const { code, local } = phoneParts(value);
  const update = (nextCode, nextLocal) => {
    const digits = String(nextLocal || "").replace(/\D/g, "").slice(0, 15 - nextCode.length + 1);
    onChange(digits ? `${nextCode}${digits}` : "");
  };

  return (
    <div className={`phone-input ${className}`.trim()}>
      <select aria-label="Country code" value={code} onChange={(event) => update(event.target.value, local)}>
        {countries.map((country) => <option value={country.code} key={`${country.label}-${country.code}`}>{country.label} ({country.code})</option>)}
      </select>
      <input
        id={id}
        name={name}
        type="tel"
        inputMode="numeric"
        autoComplete={autoComplete}
        value={local}
        onChange={(event) => update(code, event.target.value)}
        placeholder={placeholder}
        required={required}
        maxLength={18}
      />
    </div>
  );
}
