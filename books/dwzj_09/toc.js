(function(){var D=[["l","p01.html","第一章 由世子、晋王而登九五大位"],["l","p02.html","第二章 晋武开国：其命维新"],["l","p03.html","第三章 吴晋两国的南北对峙"],["l","p04.html","第四章 “王濬楼船下益州”：晋武帝平吴本末"],["l","p05.html","第五章 晋武帝对吴蜀地区的治理"],["l","p06.html","第六章 百年一遇的“太康之治”"],["l","p07.html","第七章 西晋的民族政策与民族观"],["l","p08.html","第八章 晋武帝的后宫与宫闱生活"],["l","p09.html","第九章 立储与选太子妃"],["l","p10.html","第十章 晋武帝的内忧：齐王攸夺嫡"],["l","p11.html","第十一章 党争与奢靡、清谈之风"],["l","p12.html","第十二章 “委寄失才”：晋武帝的临终托孤"],["l","p13.html","跋"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
