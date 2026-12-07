(function(){var D=[["l","p01.html","序言"],["l","p02.html","第一章 动荡中成长"],["l","p03.html","第二章 内禅嗣位"],["l","p04.html","第三章 元和新政"],["l","p05.html","第四章 讨平三镇"],["l","p06.html","第五章 征讨成德与魏博归服"],["l","p07.html","第六章 元和年间经济财政的整顿"],["l","p08.html","第七章 征讨淮西"],["l","p09.html","第八章 割据藩镇的全部平服"],["l","p10.html","第九章 以怀柔安抚为主的民族政策"],["l","p11.html","第十章 异彩纷呈的元和文化"],["l","p12.html","第十一章 晚年的变化与崇佛佞道"],["l","p13.html","第十二章 宪宗之死与身后褒贬"],["l","p14.html","附录 唐宪宗生平大事年表"],["l","p15.html","后记"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
