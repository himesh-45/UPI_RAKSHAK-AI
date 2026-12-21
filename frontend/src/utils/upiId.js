// Format check for a UPI ID (name@handle). It says nothing about whether the ID is safe;
// the server does the fraud check. Mirrors backend/app/core/vpa_verifier.check_format.
export const MAX_UPI_ID_LENGTH = 100;
const UPI_ID_PATTERN = /^[A-Za-z0-9._-]{1,50}@[A-Za-z][A-Za-z0-9]{1,29}$/;

// Returns a plain-language reason when the text is not a valid UPI ID, otherwise ''.
export function upiFormatProblem(value) {
  const text = (value || '').trim();
  if (!text) return 'Enter a UPI ID such as name@bank.';
  if (text.length > MAX_UPI_ID_LENGTH) return `A UPI ID is at most ${MAX_UPI_ID_LENGTH} characters. This one is ${text.length}.`;
  if (/\s/.test(text)) return 'A UPI ID cannot contain spaces.';
  if (text.split('@').length !== 2) return 'A UPI ID has exactly one @, in the form name@bank.';
  const [username, handle] = text.split('@');
  if (!username) return 'The part before @ is missing.';
  if (!handle) return 'The part after @ (the bank or app handle) is missing.';
  if (!UPI_ID_PATTERN.test(text)) {
    if (username.length > 50) return 'The part before @ is longer than 50 characters.';
    if (!/^[A-Za-z0-9._-]+$/.test(username)) return 'Before @ only letters, numbers, dot (.), hyphen (-) and underscore (_) are allowed.';
    return 'After @ only letters and numbers are allowed, starting with a letter (for example okhdfcbank).';
  }
  return '';
}
