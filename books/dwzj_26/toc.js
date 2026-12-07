(function(){var D=[["l","p01.html","序"],["l","p02.html","第一章 小部酋长之子"],["l","p03.html","第二章 淑勒贝勒"],["l","p04.html","第三章 聪睿恭敬汗"],["l","p05.html","第四章 承奉天命养育列国英明汗"],["l","p06.html","第五章 辽东新主"],["l","p07.html","第六章 社会剧变"],["l","p08.html","第七章 三项国策"],["l","p09.html","第八章 五大疑案"],["l","p10.html","第九章 “共治国政”"],["l","p11.html","第十章 名汗归天"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
