// middleware/asyncHandler.js
// PURPOSE: A wrapper function that eliminates the need for try-catch blocks in every controller.
// Instead of writing try-catch in every function, we wrap the function with asyncHandler.
// If any async function throws an error, asyncHandler catches it and passes it to next(),
// which sends it to our centralized errorMiddleware.

const asyncHandler = (fn) => (req, res, next) => {
  Promise.resolve(fn(req, res, next)).catch(next);
};

export default asyncHandler;
