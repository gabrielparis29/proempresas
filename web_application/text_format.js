// Capitalizes the first letter of each word as the user types, leaving the rest of each word
// untouched (so "McDonald" or an intentional acronym isn't forced to lowercase). A "word" starts
// after whitespace, a hyphen, an apostrophe, or the start of the string.
export function titleCase(value) {
  return value.replace(/(^|[^\p{L}])(\p{L})/gu, (_, before, letter) => before + letter.toUpperCase())
}
