(function(){var D=[["l","p01.html","序例"],["g","上编"],["l","p02.html","第一章 汉代与南海之交通"],["l","p03.html","第二章 康泰等之使海南诸国"],["l","p04.html","第三章 法显之归程"],["l","p05.html","第四章 南北朝时往来南海之僧人"],["l","p06.html","第五章 常骏等之使赤土"],["l","p07.html","第六章 贾耽所志广州通海夷道"],["l","p08.html","第七章 唐代往来南海之僧人"],["l","p09.html","第八章 宋代之南海"],["l","p10.html","第九章 元代之南海"],["l","p11.html","第十章 郑和之下西洋"],["g","下编"],["l","p12.html","第一章 扶南传"],["l","p13.html","第二章 真腊传"],["l","p14.html","第三章 阁婆传"],["l","p15.html","第四章 三佛齐传"],["l","p16.html","第五章 南海群岛诸国传"],["l","p17.html","第六章 马来半岛诸国传"],["l","p18.html","第七章 印度沿海诸国传"],["l","p19.html","冯承钧先生学术年表"],["l","p20.html","冯承钧与《中国南洋交通史》"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
