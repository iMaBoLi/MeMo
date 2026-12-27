"use strict";

// Fill the {blanks} of a message.
function t(text, values = {}) {
  return text.replace(/\{(\w+)\}/g, (blank, name) => (name in values ? values[name] : blank));
}
