/* Pure text rendering; translation generation belongs to the server-side API tool. */
(function(root) {
  const escape = value => value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  function createTranslator(catalog, locale) {
    const patterns = Object.keys(catalog).filter(key => /\{\w+\}/.test(key)).map(source => {
      const names = [...source.matchAll(/\{(\w+)\}/g)].map(match => match[1]);
      const parts = source.split(/\{\w+\}/);
      const literalLength = parts.join('').length;
      const pattern = parts.map(escape).reduce((result, part, i) => result + (i ? (names[i-1] === 'n' ? '(\\d+)' : '([\\s\\S]+?)') : '') + part, '');
      return {source, names, literalLength, pattern: new RegExp('^' + pattern + '$')};
    }).filter(item => item.literalLength >= 10 || item.names.every(name => name === 'n'))
      .sort((a,b) => b.literalLength - a.literalLength);
    function render(source, values) {
      const translated = catalog[source]?.[locale] || source;
      return translated.replace(/\{(\w+)\}/g, (token, name) => Object.prototype.hasOwnProperty.call(values, name) ? String(values[name]) : token);
    }
    return function translate(text, values) {
      if (values) return render(text, values);
      if (Object.prototype.hasOwnProperty.call(catalog,text)) return render(text, {});
      for (const item of patterns) {
        const match = item.pattern.exec(text);
        if (match) return render(item.source, Object.fromEntries(item.names.map((name,i) => [name,match[i+1]])));
      }
      return text;
    };
  }
  root.FieldMRVTranslationCore = {createTranslator};
  if (typeof module !== 'undefined' && module.exports) module.exports = {createTranslator};
})(globalThis);
