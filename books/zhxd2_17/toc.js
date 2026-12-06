(function(){var D=[["g","上册"],["l","p01.html","作者的话"],["l","p02.html","导言"],["l","p03.html","第一章 知识论底出发方式"],["l","p04.html","第二章 本书出发方式底理由"],["l","p05.html","第三章 所与或知识底材料"],["l","p06.html","第四章 收容与应付底工具"],["l","p07.html","第五章 认识"],["l","p08.html","第六章 思想"],["l","p09.html","第七章 摹状与规律"],["l","p10.html","第八章 接受总则"],["g","下册"],["l","p11.html","第九章 自然"],["l","p12.html","第十章 时空"],["l","p13.html","第十一章 性质，关系，东西，事体，变，动"],["l","p14.html","第十二章 因果"],["l","p15.html","第十三章 度量"],["l","p16.html","第十四章 事实"],["l","p17.html","第十五章 语言"],["l","p18.html","第十六章 命题，证实和证明"],["l","p19.html","第十七章 真假"],["l","p20.html","金岳霖先生学术年表"],["l","p21.html","中国哲学的现代化与金岳霖的《知识论》"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
