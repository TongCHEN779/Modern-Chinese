(function(){var D=[["l","p01.html","顾序"],["l","p02.html","引论"],["g","上卷"],["l","p03.html","一 论续书底不可能"],["l","p04.html","二 辨原本回目只有八十"],["l","p05.html","三 高鹗续书底依据"],["l","p06.html","四 后四十回底批评"],["l","p07.html","五 高本戚本大体的比较"],["g","中卷"],["l","p08.html","六 作者底态度"],["l","p09.html","七 《红楼梦》底风格"],["l","p10.html","八 《红楼梦》底年表"],["l","p11.html","九 《红楼梦》底地点问题"],["l","p12.html","十 八十回后底《红楼梦》"],["l","p13.html","十一 论秦可卿之死（附录）"],["g","下卷"],["l","p14.html","十二 后三十回的《红楼梦》"],["l","p15.html","十三 所谓“旧时真本《红楼梦》”"],["l","p16.html","十四 《读红楼梦杂记》选粹（附录）"],["l","p17.html","十五 唐六如与林黛玉（附录）"],["l","p18.html","十六 记《红楼复梦》（附录）"],["l","p19.html","十七 札记十则（附录）"],["g","卷末附文"],["l","p20.html","俞平伯先生学术年表"],["l","p21.html","重读《红楼梦辨》"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
