import jwt from 'jsonwebtoken';

// PURPOSE: Generates a JSON Web Token (JWT) after a successful login.
// The token securely encodes the user's ID and signs it with a secret key.
const generateToken = (id, sessionId) => {
  return jwt.sign({ id, sid: sessionId }, process.env.JWT_SECRET, {
    expiresIn: process.env.JWT_EXPIRES_IN || '7d',
  });
};

export default generateToken;
