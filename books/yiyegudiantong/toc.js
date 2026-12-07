(function(){var D=[["l","p01.html","第一章 让我们先来做个暖身操"],["l","p02.html","第二章 请给自己40分钟，我们给你400年"],["l","p03.html","第三章 古典音乐名人堂"],["l","p04.html","第四章 名曲攻略指南"],["l","p05.html","第五章 如何购买你的第一张古典CD"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
