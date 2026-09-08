import { useEffect } from "react";
import AppRoutes from "./AppRoutes";

function App() {
  useEffect(() => {
    const isEditableTarget = (target) => {
      if (!target) return false;
      const tagName = target.tagName?.toLowerCase();
      const isTextField = tagName === "input" || tagName === "textarea";
      const isEditable = target.isContentEditable;
      const isReadOnly = target.readOnly || target.disabled;
      return (isTextField || isEditable) && !isReadOnly;
    };

    const preventBackspaceNavigation = (event) => {
      if (event.key === "Backspace" && !isEditableTarget(event.target)) {
        event.preventDefault();
      }
    };

    window.addEventListener("keydown", preventBackspaceNavigation);
    return () => window.removeEventListener("keydown", preventBackspaceNavigation);
  }, []);

  return <AppRoutes />;
}

export default App;
