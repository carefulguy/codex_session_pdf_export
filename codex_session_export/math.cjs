const {mathjax} = require("mathjax-full/js/mathjax.js");
const {TeX} = require("mathjax-full/js/input/tex.js");
const {SVG} = require("mathjax-full/js/output/svg.js");
const {liteAdaptor} = require("mathjax-full/js/adaptors/liteAdaptor.js");
const {RegisterHTMLHandler} = require("mathjax-full/js/handlers/html.js");
require("mathjax-full/js/input/tex/AllPackages.js");
const adaptor = liteAdaptor();
RegisterHTMLHandler(adaptor);
const tex = new TeX({packages:["base","ams","newcommand","boldsymbol"],
  formatError: (_, error) => {throw error;}});
const doc = mathjax.document("", {InputJax: tex, OutputJax: new SVG({fontCache:"none"})});
const equations = JSON.parse(require("fs").readFileSync(0,"utf8"));
console.log(JSON.stringify(equations.map(([source, display]) => {
  try {
    const output = doc.convert(source,{display});
    return adaptor.outerHTML(adaptor.firstChild(output));
  } catch (error) {return null;}
})));
