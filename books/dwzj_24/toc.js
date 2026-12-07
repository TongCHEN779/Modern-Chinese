(function(){var D=[["l","p01.html","序言"],["l","p02.html","第一章 十岁登极的小皇帝"],["l","p03.html","第二章 万历新政的展开"],["l","p04.html","第三章 大婚"],["l","p05.html","第四章 亲操政柄"],["l","p06.html","第五章 宫闱生活"],["l","p07.html","第六章 皇太子常洛"],["l","p08.html","第七章 怠于临朝"],["l","p09.html","第八章 地下宫殿——定陵"],["l","p10.html","跋"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
