(function(){var D=[["l","p01.html","序"],["l","p02.html","前言"],["l","p03.html","第一章 西夏王国的形成"],["l","p04.html","第二章 与北宋、辽鼎立的前期西夏王国"],["l","p05.html","第三章 与金、南宋鼎立的后期西夏王国"],["l","p06.html","第四章 西夏的社会形态"],["l","p07.html","结束语"],["l","p08.html","附录一 西夏拓跋氏世系表"],["l","p09.html","附录二 西夏州名表"],["l","p10.html","附录三 西夏大事年表"],["l","p11.html","再版后记"],["l","p12.html","吴天墀先生学术年表"],["l","p13.html","我读《西夏史稿》"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
