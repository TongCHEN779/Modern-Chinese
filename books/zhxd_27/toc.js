(function(){var D=[["l","p01.html","自序"],["l","p02.html","分析的内容"],["l","p03.html","(Ⅰ)楔子"],["l","p04.html","(Ⅱ)正文(一)(科学部分)"],["l","p05.html","(Ⅲ)正文(二)(玄学部分)"],["l","p06.html","(Ⅳ)尾声"],["l","p07.html","附录 海天中关于治哲学回想的一瞥"],["l","p08.html","罗志希先生学术年表"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
