(function(){var D=[["g","诗言志辨"],["l","p01.html","诗言志辨序"],["l","p02.html","诗言志"],["l","p03.html","比兴"],["l","p04.html","诗教"],["l","p05.html","正变"],["g","经典常谈"],["l","p06.html","经典常谈序"],["l","p07.html","《说文解字》第一"],["l","p08.html","《周易》第二"],["l","p09.html","《尚书》第三"],["l","p10.html","《诗经》第四"],["l","p11.html","三《礼》第五"],["l","p12.html","《春秋》三传第六（《国语》附）"],["l","p13.html","四书第七"],["l","p14.html","《战国策》第八"],["l","p15.html","《史记》《汉书》第九"],["l","p16.html","诸子第十"],["l","p17.html","辞赋第十一"],["l","p18.html","诗第十二"],["l","p19.html","文第十三"],["g","附录"],["l","p20.html","朱自清先生学术年表"],["l","p21.html","朱自清古典文学研究述略"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
