(function(){var D=[["l","p01.html","一 楔子"],["l","p02.html","二 宦官"],["l","p03.html","三 外戚"],["l","p04.html","四 黄巾"],["l","p05.html","五 历史和文学"],["l","p06.html","六 后汉的地理"],["l","p07.html","七 董卓的扰乱"],["l","p08.html","八 曹操是怎样强起来的"],["l","p09.html","九 曹孟德移驾幸许都"],["l","p10.html","十 袁绍和曹操的战争"],["l","p11.html","十一 赤壁之战的真相"],["l","p12.html","十二 刘备取益州和孙权取荆州"],["l","p13.html","十三 替魏武帝辨诬"],["l","p14.html","十四 从曹操到司马懿"],["l","p15.html","十五 替魏延辨诬"],["l","p16.html","十六 姜维和钟会"],["l","p17.html","十七 孙吴为什么要建都南京"],["l","p18.html","十八 司马懿如何人？"],["l","p19.html","十九 司马氏之兴亡"],["l","p20.html","二十 晋代豪门斗富"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
