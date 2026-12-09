/* Section colours: tags <html> with data-sec from the page path, before first paint. Colours live in assets/theme.css. */
(function(){var p=location.pathname.replace(/index\.html$/,""),s="data";
if(/^\/(planning\.html|class-ma\/)/.test(p))s="tools";
else if(/^\/(postcode-report\/|planning-appraisal\/|report\.html)/.test(p))s="reports";
else if(/^\/(monday-brief\/|brief\.html|unsubscribe\.html)/.test(p))s="brief";
else if(/^\/(methodology|about|terms|privacy)\.html/.test(p))s="read";
document.documentElement.setAttribute("data-sec",s);})();
