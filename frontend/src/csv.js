/**
 * Write CSV that survives commas, quotes and line breaks. A cell that starts like a formula gets a
 * single quote in front, so a spreadsheet shows it as text. The server removes that quote on import.
 */
const LOOKS_LIKE_FORMULA = /^'*[=+\-@\t\r]/

export function toCsv(rows) {
  return rows.map(row => row.map(cell => {
    const text = typeof cell === 'number' ? String(cell) : String(cell ?? '')
    const safe = typeof cell !== 'number' && LOOKS_LIKE_FORMULA.test(text) ? `'${text}` : text
    return /[",\r\n]/.test(safe) ? `"${safe.replaceAll('"', '""')}"` : safe
  }).join(',')).join('\r\n') + '\r\n'
}
