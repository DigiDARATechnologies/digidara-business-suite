/** No chat text is persisted or eligible for automatic provider history. */
let epoch = 0;

export function purgeLegacyChatHistory() {
    try {
        const keys: string[] = [];
        for (let i = 0; i < localStorage.length; i++) {
            const key = localStorage.key(i);
            if (key?.startsWith('digidara_chatbot_')) keys.push(key);
        }
        keys.forEach(key => localStorage.removeItem(key));
    } catch { /* Storage may be unavailable; never restore history from it. */ }
}

export function chatPrivacyEpoch() { return epoch; }

export function resetChatPrivacy() {
    epoch++;
    purgeLegacyChatHistory();
    window.dispatchEvent(new Event('people:chat-reset'));
}

export function subscribeChatPrivacy(listener: () => void) {
    const changed = () => { purgeLegacyChatHistory(); listener(); };
    window.addEventListener('people:chat-reset', changed);
    window.addEventListener('people:session-changed', changed);
    window.addEventListener('storage', changed);
    return () => {
        window.removeEventListener('people:chat-reset', changed);
        window.removeEventListener('people:session-changed', changed);
        window.removeEventListener('storage', changed);
    };
}

export function chatRequestIsCurrent(controller: AbortController, capturedEpoch: number,
                                     capturedGeneration: number, generation: number) {
    return !controller.signal.aborted && capturedEpoch === epoch && capturedGeneration === generation;
}
