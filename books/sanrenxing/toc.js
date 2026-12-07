(function(){var D=[["l","p01.html","楔子"],["l","p02.html","第一章 破落与困顿"],["l","p03.html","第二章 “礼物”的筹备"],["l","p04.html","第三章 “母亲娶媳妇”"],["l","p05.html","第四章 寂寞与孤独"],["l","p06.html","第五章 烦苦与怆恼"],["l","p07.html","第六章 从“广平兄”到“小鬼”"],["l","p08.html","第七章 “广平少爷”"],["l","p09.html","第八章 “害群之马”"],["l","p10.html","第九章 “向着爱的方向奔驰”"],["l","p11.html","第十章 大波与大爱"],["l","p12.html","第十一章 海边的“傻孩子”"],["l","p13.html","第十二章 碧月照大夜"],["l","p14.html","第十三章 第一次离别"],["l","p15.html","第十四章 小红象"],["l","p16.html","第十五章 第二次离别"],["l","p17.html","第十六章 夫与妻之间"],["l","p18.html","第十七章 尾声：历史与文献"],["l","p19.html","后记 黄昏中的沉思"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
