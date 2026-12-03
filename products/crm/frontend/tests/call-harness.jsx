import React, { useState } from "react";
import { createRoot } from "react-dom/client";
import Drawer from "../src/components/UI/Drawer.jsx";
import { useLeadCall, LeadCallPanel } from "../src/components/shared/LeadCall.jsx";
function Harness() {
  const [open, setOpen] = useState(true);
  const control = useLeadCall(1, 1);
  return <><button onClick={() => setOpen(true)}>Open lead</button><Drawer open={open} title="Test lead" onClose={() => setOpen(false)} closeDisabled={Boolean(control.locked)}><LeadCallPanel control={control} canCall /></Drawer></>;
}
createRoot(document.getElementById("root")).render(<Harness />);
