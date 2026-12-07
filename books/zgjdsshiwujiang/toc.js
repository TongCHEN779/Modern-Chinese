(function(){var D=[["l","p01.html","《名家通识讲座书系》总序"],["l","p02.html","绪言"],["l","p03.html","第一讲 近代中国鸦片烟毒"],["l","p04.html","第二讲 近代中国不平等条约"],["l","p05.html","第三讲 近代中国通商口岸"],["l","p06.html","第四讲 近代中国抵制洋货运动"],["l","p07.html","第五讲 近代中国著名实业家"],["l","p08.html","第六讲 近代中国富商大贾"],["l","p09.html","第七讲 近代中国中层社会"],["l","p10.html","第八讲 近代中国股市兴衰"],["l","p11.html","第九讲 近代中国风俗流变"],["l","p12.html","第十讲 近代中国社会思潮"],["l","p13.html","第十一讲 近代中国海派文化"],["l","p14.html","第十二讲 近代中国乡村建设运动"],["l","p15.html","第十三讲 近代中国国共合作"],["l","p16.html","第十四讲 近代中国灾荒人祸"],["l","p17.html","第十五讲 近代中国公共卫生"],["l","p18.html","后记"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
