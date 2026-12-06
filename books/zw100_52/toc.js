(function(){var D=[["l","p001.html","老鲁"],["l","p002.html","鸡鸭名家"],["l","p003.html","邂逅"],["l","p004.html","羊舍一夕"],["l","p005.html","王全"],["l","p006.html","塞下人物记"],["l","p007.html","黄油烙饼"],["l","p008.html","异秉"],["l","p009.html","受戒"],["l","p010.html","岁寒三友"],["l","p011.html","寂寞和温暖"],["l","p012.html","晚饭后的故事"],["l","p013.html","七里茶坊"],["l","p014.html","鸡毛"],["l","p015.html","故里杂记"],["l","p016.html","徙"],["l","p017.html","故乡人"],["l","p018.html","晚饭花"],["l","p019.html","皮凤三楦房子"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
