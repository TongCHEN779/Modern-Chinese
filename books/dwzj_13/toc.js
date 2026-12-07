(function(){var D=[["l","p01.html","第一章 青少年生活"],["l","p02.html","第二章 晋阳起兵"],["l","p03.html","第三章 统一战争"],["l","p04.html","第四章 玄武门之变"],["l","p05.html","第五章 正式即位"],["l","p06.html","第六章 抚民以静"],["l","p07.html","第七章 任贤致治"],["l","p08.html","第八章 求谏与纳谏"],["l","p09.html","第九章 贞观法制"],["l","p10.html","第十章 封建侯王与修《氏族志》"],["l","p11.html","第十一章 统一边疆"],["l","p12.html","第十二章 开明的民族政策"],["l","p13.html","第十三章 “偃武修文”的措施"],["l","p14.html","第十四章 以史为鉴"],["l","p15.html","第十五章 抑佛崇道的宗教思想"],["l","p16.html","第十六章 废立太子之争"],["l","p17.html","第十七章 宫闱生活与爱好"],["l","p18.html","附录 历史上对唐太宗和“贞观之治”的评价与讨论"],["l","p19.html","后记"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
