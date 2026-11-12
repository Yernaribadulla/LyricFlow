import dictionary from '../../extension/translations.json';
import {translate, translateTree} from '../../extension/localize.js';
export type Language='ru'|'en';
let language: Language='ru';
try {language=localStorage.getItem('lyricflow-language')==='en'?'en':'ru';} catch { /* Non-browser tests. */ }
export const t=(text: string, lang: Language=language)=>translate(text,lang,dictionary);
export function setLanguage(value: Language) {
  language=value;
  document.documentElement.lang=value;
  try {localStorage.setItem('lyricflow-language',value);} catch { /* Storage may be unavailable. */ }
}
export const getLanguage=()=>language;
export const translateUI=(root: HTMLElement)=>translateTree(root,language,dictionary);

/** Provider diagnostics contain counts, never song lyrics. */
export function diagnostic(text: string) {
  return text.split('; ').map(part=>{
    const match=part.match(/^(Метаданные и позиция совпадают: |несовпадающих с похожим названием: )(\d+)( источника)?$/);
    return match ? t(match[1]+'{count}'+(match[3]||'')).replace('{count}',match[2]) : t(part);
  }).join('; ');
}
