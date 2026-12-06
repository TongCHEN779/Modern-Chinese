(function(){var D=[["l","p01.html","自序"],["l","p02.html","第一章 上古田制之推测及土地私有制之成立"],["l","p03.html","第二章 两汉之均产运动"],["l","p04.html","第三章 北朝隋唐之均田制度"],["l","p05.html","第四章 均田制度破坏后之唐宋元"],["l","p06.html","万国鼎先生学术年表"],["l","p07.html","万国鼎与《中国田制史》"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
