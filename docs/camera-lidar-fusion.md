# Camera-LiDAR Fusion

## Description

O projeto de fusão Camera-LiDAR tem como objetivo a percepção e estimação de posição dos cones na pista, aproveitando das capacidades de inferência das redes neurais através da camera, e da extrema precisão das pointclouds geradas pelo LiDAR. Para isso, é necessario projetar os pontos 3D gerados pelo LiDAR na imagem 2D da camera, isto é, saber onde cada ponto 3D estaria localizado na imagem se transformado em um ponto 2D. Dessa forma, conseguimos conversar os dois sensores pois ambos estão atuando no "mesmo mundo". Tudo isso é feito atraves de transformações lineares, onde, para cada ponto é calculado onde ele é localizado no mundo 2D. Com isso, conseguimos filtrar de, forma simples, os pontos que atingem o cone.

## Integração do LiDAR com ROS2

Para que seja possivel extrair dados do LiDAR e integrar com o ROS e, posteriormente, com a arquitetura do pampas, é necessario de um driver. Normalmente, a fabricante disponibiliza esse driver pronto, juntamente com um nó em ROS2, que vai extrair a pointcloud e publicar na rede ROS uma pointcloud no formato que esperamos.

Durante o projeto foi utilizado 2 modelos diferentes, um Velodyne VLP-16 e um Ouster OS-1.

Driver da Velodyne: https://github.com/ros-drivers/velodyne

Driver da OS1: https://github.com/ouster-lidar/ouster-ros.git

Para o caso do OS1, provavelmente é necessario clonar com o seguinte comando: git clone --recurse-submodules https://github.com/ouster-lidar/ouster-ros.git

Em ambos, é necessario buildar alguns pacotes em uma ordem especifica, ate que possa ser executado o nó principal, tudo isso esta descrito no README de cada um.

## Arquitetura 

Agora temos disponivel os dados dos sensores em funcionamento, é necessario entender a pipeline do projeto (Isso ja leva em conta que as imagens da camera ja esta sendo publicada).

Basicamente temos 2 sensores alimentando o nó principal paralelamente

Imagens da câmera ---------------->
                                            --------> Nó de fusão
Pointclouds do LiDAR ------------->

Toda a pipeline roda em um só nó, que vai se inscrever na pointcloud e na imagem dos sensores em um dado
timestamp, aplicar a transformação linear para cada ponto, filtrar os pontos que atingem cones, e com isso estimar 
a posição utilizando algum algoritmo que encontre a média entre os pontos. Dessa forma, estimamos a posição do cone baseado apenas nos pontos que atingem ele.


