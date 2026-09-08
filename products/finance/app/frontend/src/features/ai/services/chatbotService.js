import api from '../../../services/api';

export const sendChatbotMessage = async (message) => {
  const response = await api.post('/chatbot', { message }, {
    // Groq may retry once before the backend returns its rule-based fallback.
    timeout: 35000,
  });
  return response.data;
};
