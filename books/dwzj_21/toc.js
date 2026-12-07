(function(){var D=[["l","p01.html","一 入继大统"],["l","p02.html","二 嘉靖初政"],["l","p03.html","三 大礼之争"],["l","p04.html","四 更定祀典"],["l","p05.html","五 伸张君权"],["l","p06.html","六 道教之崇"],["l","p07.html","七 承天之行"],["l","p08.html","八 多事后宫"],["l","p09.html","九 严嵩专权"],["l","p10.html","十 “北虏”叩关"],["l","p11.html","十一 南倭登岸"],["l","p12.html","十二 土木繁兴"],["l","p13.html","十三 两项改革"],["l","p14.html","十四 一朝晏驾"],["l","p15.html","后记"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
