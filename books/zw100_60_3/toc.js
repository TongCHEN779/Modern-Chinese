(function(){var D=[["l","p01.html","道不尽的香港"],["l","p02.html","自序"],["l","p03.html","第一章 蝶影"],["l","p04.html","第二章 血色岛屿"],["l","p05.html","第三章 寂寞云园"],["l","p06.html","第四章 惊变"],["l","p07.html","第五章 花魂"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
