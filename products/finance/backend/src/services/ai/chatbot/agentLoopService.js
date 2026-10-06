import { getGroqAgentCompletion } from './groqService.js';
import { AGENT_TOOLS_SCHEMA, executeTool } from './agentTools.js';

const MAX_ITERATIONS = 5;

const SYSTEM_PROMPT = `You are DigiDARA AI Finance Assistant inside an authenticated finance ERP.
Use the provided tools to answer user questions about their financial data.
Follow these strict rules:
1. Never invent financial values, records, relationships, or features. If data is unavailable, explain that you don't have the data.
2. Never disclose or infer API keys, passwords, database credentials, raw SQL, or private implementation details.
3. Keep answers concise, professional, and under 160 words.
4. Use Indian currency formatting with Rs.
5. Clearly distinguish collected revenue, billed amount, outstanding amount, expenses, and net profit.
6. When responding with data, structure your response as JSON in the following format so the frontend can render it nicely:
   For plain text: { "type": "text", "message": "Your text here" }
   For a single key metric: { "type": "metric", "message": "The total revenue is Rs. 100,000", "data": { "label": "Revenue", "value": "Rs. 100,000" } }
   For a list/table: { "type": "table", "message": "Here are the top clients", "columns": ["Client", "Amount"], "rows": [["Acme Corp", "Rs. 50,000"]] }
   For navigation: { "type": "navigation", "message": "Opening invoices", "route": "/invoices" }

You MUST always return the final response as a JSON string matching one of the formats above. Do NOT wrap it in markdown code blocks.
`;

export const executeAgentLoop = async (userMessage, conversationHistory, tenantId, userId, fallbackReply = '') => {
  const safeFallback = String(fallbackReply || '').trim();
  const fallbackResult = (reason) => ({
    reply: safeFallback || 'The AI service is temporarily unavailable. Please try again shortly.',
    type: 'text',
    source: safeFallback ? 'live_database_fallback' : 'error',
    fallbackUsed: true,
    fallbackReason: reason,
  });
  const messages = [
    { role: 'system', content: SYSTEM_PROMPT },
  ];
  
  // Append historical messages
  if (Array.isArray(conversationHistory)) {
    conversationHistory.forEach(msg => {
      if (msg.role === 'user') {
        messages.push({ role: 'user', content: msg.text });
      } else if (msg.role === 'bot') {
        messages.push({ role: 'assistant', content: msg.text });
      }
    });
  }

  // Ensure current message is at the end if it's not already in history
  if (!conversationHistory || conversationHistory.length === 0 || conversationHistory[conversationHistory.length - 1].text !== userMessage) {
    messages.push({ role: 'user', content: userMessage });
  }

  let iterations = 0;
  
  while (iterations < MAX_ITERATIONS) {
    iterations++;
    
    let completionMessage;
    try {
      completionMessage = await getGroqAgentCompletion({
        messages,
        tools: AGENT_TOOLS_SCHEMA,
        userId
      });
    } catch (error) {
      console.error("[Agent Loop] LLM call failed:", error.message);
      return fallbackResult('provider_error');
    }
    
    if (!completionMessage) {
      return fallbackResult('provider_unavailable');
    }
    
    // Add the assistant's message to the history
    messages.push(completionMessage);

    if (completionMessage.tool_calls && completionMessage.tool_calls.length > 0) {
      // Execute all tool calls
      for (const toolCall of completionMessage.tool_calls) {
        const functionName = toolCall.function.name;
        let args = {};
        try {
          args = JSON.parse(toolCall.function.arguments);
        } catch (e) {
          console.error("Failed to parse tool args:", toolCall.function.arguments);
        }
        
        let toolResult;
        try {
          toolResult = await executeTool(functionName, args, tenantId);
        } catch (error) {
          console.error(`Tool execution failed for ${functionName}:`, error.message);
          toolResult = { success: false, error: error.message };
        }
        
        messages.push({
          role: "tool",
          tool_call_id: toolCall.id,
          name: functionName,
          content: JSON.stringify(toolResult)
        });
      }
      // Loop continues with the new tool messages appended
    } else {
      // Agent provided a final response
      const content = completionMessage.content || "";
      try {
        // Attempt to parse structured response
        let parsed = content;
        // Clean markdown block if present
        if (content.startsWith('```json')) {
          parsed = content.replace(/^```json\s*/, '').replace(/\s*```$/, '');
        } else if (content.startsWith('```')) {
          parsed = content.replace(/^```\s*/, '').replace(/\s*```$/, '');
        }
        
        const jsonResponse = JSON.parse(parsed);
        
        return {
          reply: jsonResponse.message || "Done.",
          type: jsonResponse.type || "text",
          data: jsonResponse.data || null,
          columns: jsonResponse.columns || [],
          rows: jsonResponse.rows || [],
          route: jsonResponse.route || null,
          source: 'live_database',
          fallbackUsed: false
        };
      } catch (e) {
        // Fallback to raw text if LLM failed to output JSON
        return {
          reply: content,
          type: "text",
          source: 'live_database',
          fallbackUsed: true
        };
      }
    }
  }
  
  return fallbackResult('iteration_limit');
};
