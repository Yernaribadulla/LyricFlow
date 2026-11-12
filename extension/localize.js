// Only interface strings are registered here. Lyrics, track names and user input stay untouched.
const indexes=new WeakMap();
const originals=new WeakMap();
export function translate(text, language, dictionary) {
  const key=text.trim();
  let index=indexes.get(dictionary);
  if(!index) {
    index=new Map();
    for(const [key,pair] of Object.entries(dictionary)) {for(const value of pair)if(!index.has(value))index.set(value,pair);index.set(key,pair);}
    indexes.set(dictionary,index);
  }
  const pair=index.get(key);
  return pair ? text.replace(key,pair[language==='en'?1:0]) : text;
}

export function translateTree(root, language, dictionary) {
  const walker=document.createTreeWalker(root,NodeFilter.SHOW_TEXT);
  while(walker.nextNode()) {
    const node=walker.currentNode;
    if(node.parentElement?.closest('[data-user-content],script,style,textarea,input'))continue;
    const previous=originals.get(node);
    const original=previous?.rendered===node.nodeValue ? previous.original : node.nodeValue || '';
    const value=translate(original,language,dictionary);
    originals.set(node,{original,rendered:value});
    if(value!==node.nodeValue)node.nodeValue=value;
  }
  for(const element of root.querySelectorAll('[title],[placeholder],[aria-label]')) {
    if(element.closest('[data-user-content]'))continue;
    for(const name of ['title','placeholder','aria-label']) {
      const value=element.getAttribute(name);
      if(value)element.setAttribute(name,translate(value,language,dictionary));
    }
  }
}
