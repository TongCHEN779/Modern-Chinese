(function(){var D=[["l","p01.html","寻找李一冰"],["l","p02.html","第一章 食蓼少年"],["l","p03.html","第二章 变法与党争"],["l","p04.html","第三章 马入尘埃"],["l","p05.html","第四章 黄楼"],["l","p06.html","第五章 乌台诗狱"],["l","p07.html","第六章 黄州五年"],["l","p08.html","第七章 飘泊江淮"],["l","p09.html","第八章 风雨京华"],["l","p10.html","第九章 书斋内外"],["l","p11.html","第十章 杭州去来"],["l","p12.html","第十一章 颍州·扬州·定州"],["l","p13.html","第十二章 惠州流人"],["l","p14.html","第十三章 海外东坡"],["l","p15.html","第十四章 北归"],["l","p16.html","后记"],["l","p17.html","缥缈孤鸿影：父亲与《苏东坡新传》"],["l","p18.html","附录 苏轼及宋大事年表"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
