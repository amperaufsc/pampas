# Controle lateral e longitudinal do carro no FSDS

## Running & Launching

```bash
    ros2 run control control_node.py
   ```

```bash
    ros2 launch control control.launch.py
   ```

> Os nós e launches antigos (`motion_control_node.py`, `motion_control_node_life.py`,
> `control.launch.py` e `control_lifecycle.launch.py`) foram preservados. O novo
> controlador KLS usa `kls_control_node.py`, `kls_control_node_life.py`,
> `kls_control.launch.py` e `kls_control_lifecycle.launch.py`.

## Overview
Este repositório contém a implementação do sistema de **controle de um carro autônomo**, responsável por garantir o correto seguimento de trajetória e a manutenção da velocidade desejada. O controle do veículo é organizado em três principais módulos:

- **Controle Longitudinal** (velocidade)
- **Controle Lateral de Alto Nível** (seguimento de trajetória)
- **Controle Lateral de Baixo Nível** (atuador de direção)

### Controlador longitudinal:

É responsável por garantir que o veículo alcance a velocidade desejada e mantenha essa velocidade ao longo do tempo, mesmo diante de perturbações. Sua estratégia de controle é realizada por meio de um **controlador PID (Proporcional–Integral–Derivativo)**, que atua sobre o erro entre a velocidade desejada e a velocidade atual do veículo.

### Controlador lateral de alto nível:

É responsável por receber o caminho calculado pelo módulo de path planning e determinar o ângulo de esterçamento desejado para que o veículo siga corretamente esse caminho e se mantenha dentro da trajetória desejada. Sua estratégia de controle utiliza o KLS (Kinematics Lateral Speed), que calcula o ângulo de direção ideal com base em erros geométricos, como: erro lateral em relação à trajetória e erro de orientação do veículo, com isso o valor de esterçamento calculado é então enviado para o controle lateral de baixo nível.

### Controlador lateral de baixo nível:

Atua diretamente sobre o **atuador da direção, este r**ecebe o valor de esterçamento desejado e manda um sinal de PWM, garantindo que esse ângulo seja efetivamente atingido pelas rodas do veículo. Esse controle também é realizado por meio de um **controlador PID**, que atua sobre o erro entre: ângulo de esterçamento desejado e o ângulo de esterçamento real medido no sistema.

## KLS refatorado (ROS 2)

Implementação da equação (58) de *World Electric Vehicle Journal*, 2022,
13, 100, DOI: https://doi.org/10.3390/wevj13060100. Os erros seguem (51) e
(52): `ey` positivo à esquerda do caminho e `eh` da tangente para a velocidade.
O erro angular considera `atan2(vy, vx)` quando há velocidade lateral disponível;
`atan2` substitui a ambiguidade do arco-seno por um ângulo normalizado.
A lei usa `vx`, não o módulo da velocidade. O modelo dinâmico/Pacejka do artigo
descreve o veículo e não constitui um modelo de pneus implementado no KLS.

A lei permanece no módulo `control/motion/lateral/kls_lateral_motion_controller_refactored.py`,
independente de ROS. O KLS antigo continua em
`control/motion/lateral/kls_lateral_motion_controller.py`. Os novos nós
(`kls_control_node.py` e `kls_control_node_life.py`) compartilham
`control/motion/high_level_control`; os nós antigos (`motion_control_node.py` e
`motion_control_node_life.py`) foram preservados. A curvatura é calculada por
ajuste quadrático local **paramétrico em comprimento de arco**, com NumPy,
usando a forma geométrica de (59):
`k = (x' y'' - y' x'') / (x'^2 + y'^2)^(3/2)`.
Isso altera o ajuste geométrico do artigo, que usa `y=f(x)`, para permitir trechos
verticais e tornar o resultado independente da orientação do mapa. A referência
é a projeção no segmento mais próximo; não há look-ahead. Pontos consecutivos
repetidos são removidos e dois pontos distintos representam um segmento reto.

### Entradas e saída

No novo bringup `amp_as_bringup_mapper_kls.launch.py` (o bringup antigo
`amp_as_bringup_mapper.launch.py` foi preservado):

| Tópico | Tipo ROS 2 | Contrato |
| --- | --- | --- |
| `/path_concatenated` | `nav_msgs/Path` | Caminho ordenado no sentido de avanço; `header.frame_id` e timestamp obrigatórios. |
| `/kls_test/path` | `nav_msgs/Path` | Caminho re-carimbado pelo auxiliar `kls_test_velocity.py` para o timestamp da odometria. |
| `/orbslam/odom` | `nav_msgs/Odometry` | Pose da câmera. `twist` é ignorado pelo controle. |
| `/vehicle/velocity` | `geometry_msgs/TwistStamped` | Velocidade no ponto de referência do veículo; `linear.x` longitudinal e `linear.y` lateral, em m/s. `header.frame_id: base_link` por padrão; timestamp de aquisição obrigatório. |
| `/control` | `fs_msgs/ControlCommand` | `steering`: -1 esquerda, 0 centro, +1 direita. `throttle` e `brake` seguem o controlador longitudinal existente. |

Os tópicos relativos `path`, `odom` e `control` respeitam os remappings do launch.
`velocity_topic` é configurável. Pose e velocidade usam QoS de sensores
(best effort, compatível também com publicadores reliable). O frame da velocidade deve coincidir com
`reference_frame`. O produtor deve fornecer velocidade no ponto de referência,
expressa nos seus eixos (x frente, y esquerda, z cima), e não na câmera ou no mapa.
Se só houver velocidade longitudinal, publique `linear.y: 0.0`; isso assume
sideslip nulo. A interface aceita uma estimativa produzida por fusão de sensores,
CAN ou encoders. Uma IMU isolada não fornece velocidade absoluta; não é feita
integração de aceleração neste controlador. O adaptador atual do mapper ainda
publica uma velocidade fictícia em `Odometry.twist`, ignorada por este controle.

**Sem um produtor de velocidade, o controlador aguarda e publica parada.**
Não existe velocidade fixa de fallback. Mensagens ausentes, inválidas, futuras
ou mais antigas que os timeouts produzem `steering=0`, `throttle=0`, `brake=1`
e reiniciam o estado do PID longitudinal. O KLS exige avanço; ré é rejeitada.
Abaixo de `min_speed`, publica direção neutra para evitar a divisão por zero de
(58); com entradas válidas, o longitudinal continua podendo comandar a partida.
O domínio singular `1-k*ey <= min_frenet_denominator` também produz parada.

`/ey` é em metros e `/eh` em graus; `/speed` é a velocidade longitudinal recebida.
`reference_path` e `/steering_arrow` usam `control_frame`; a seta inclui o yaw do
veículo e o ângulo físico calculado, antes da normalização do atuador.

### Câmera, frames e configuração

Edite `config/pampas_params.yaml` para o bringup, ou
`control/config/control_parameters.yaml` para o launch isolado.

- `wheelbase`: distância entre eixos em metros. O valor legado de 1 m deve ser medido.
- `steering_left_limit_deg` / `steering_right_limit_deg`: ângulos físicos positivos,
  em graus, para cada lado. Os valores legados de 35 graus devem ser calibrados.
- `camera_x/y/z`: vetor **ponto de referência → câmera**, expresso nos eixos do
  ponto de referência, em metros. Use preferencialmente o centro do eixo traseiro
  como origem do modelo cinemático, identificada por `reference_frame`.
- `camera_roll/pitch/yaw`: orientação do camera-link publicado em relação ao
  referencial do veículo, em radianos, convenção Rz(yaw) Ry(pitch) Rx(roll).
  Todos os seis valores começam em zero por falta de calibração física.
- A transformação aplicada é `T_mundo_referencia = T_mundo_camera * inv(T_referencia_camera)`.
  A altura e a inclinação participam da transformação antes da projeção XY.
- O wrapper em `orbslam3_ros2/src/slam_node.cc` já converte os eixos ópticos
  para ROS. Não aplique novamente a rotação óptica nas extrínsecas do controle.
- `control_frame`: `map` por padrão. Pose e caminho são transformados via TF2
  nesse referencial. O bringup usa uma transformação identidade `map → orbslam3`,
  cujo quaternion foi corrigido para `(0, 0, 0, 1)`. Isso mantém a hipótese
  existente de mapas coincidentes; se as origens diferirem, calibre essa TF.
- `Key` e `Keh` são os ganhos positivos da equação (58); os valores existentes
  foram preservados, sem alegar sintonia no veículo.
- `fit_points`: quantidade de pontos para o ajuste local, no mínimo 3.
- `min_speed`: limiar de velocidade longitudinal, padrão 0,1 m/s.
- `odom_timeout`, `velocity_timeout`, `path_timeout`: idade máxima em segundos.

`Key`, `Keh`, `Kp`, `Ki`, `Kd`, `speed` e `sampling_period` podem ser ajustados
por parâmetros ROS 2 durante a execução; valores inválidos são rejeitados antes
de alterar o estado. Geometria, frames, tópicos e timeouts são somente leitura:
altere o YAML e reinicie o nó para aplicá-los. Os nomes dos nós, launches e tipos
de mensagem de controle existentes foram preservados.

### Integração e testes

O bringup antigo inclui o controle lifecycle antigo. O novo bringup
`amp_as_bringup_mapper_kls.launch.py` troca o controle pelo novo launch lifecycle,
inclui o nó `kls_test_velocity.py` para publicar `/vehicle/velocity` e mapeia
`/kls_test/path`, `/control`, `/steering_arrow` e `/kls_test/tf_static` conforme
o contrato do controlador. O bringup antigo não foi alterado.

Para reconstruir e testar no workspace ROS 2, com as dependências disponíveis:

```bash
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 colcon build --packages-select control
source install/setup.bash
colcon test --packages-select control --ctest-args -R 'kls_'
colcon test-result --verbose
```

Teste numérico independente de ROS:

```bash
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONPATH=src/amp_control \
  python3 -m pytest -q src/amp_control/test/test_kls.py
```

Os testes verificam sinais de correção, curvatura e feedforward, invariância a
rotação/translação, extrínsecas 3D, velocidade baixa/nula, dados inválidos,
singularidade de Frenet, convergência em modelo cinemático, callbacks ROS,
transformação TF e transições lifecycle. Não substituem calibração, ensaios em
simulação dinâmica ou validação física do veículo e da cadeia CAN.

### Auxiliar para testar com rosbag

O executável `kls_test_velocity.py` recebe `/orbslam/odom` e o último caminho de
`/path_concatenated`. A cada odometria, publica:

- `/vehicle/velocity` (`TwistStamped`): velocidade longitudinal **de teste**,
  configurada por `test_speed` em m/s, lateral zero, frame `base_link`.
- `/kls_test/path` (`Path`): cópia do caminho com `header.stamp` e timestamps das
  poses iguais aos da odometria. Coordenadas e frames do caminho são preservados.
  Esse modo trata o último caminho como referência estática, inclusive em loop
  do mesmo bag. Um caminho vazio/inválido com menos de dois pontos limpa o cache.

Também publica uma TF estática identidade válida `map → orbslam3`, com quaternion
`(0,0,0,1)`, em **`/kls_test/tf_static`**, usando durabilidade transient local.
Essa hipótese de origens coincidentes é apenas para esse teste. As mensagens
originais do bag não são modificadas e a TF inválida gravada fica isolada do
controlador por remapping. Não publica `/clock`: use o relógio do bag.

Recompile e, após encerrar o auxiliar e controlador anteriores, execute:

```bash
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 colcon build --packages-select control
source install/setup.bash
ros2 run control kls_test_velocity.py --ros-args -p test_speed:=1.5
```

Em outro terminal, com o mesmo workspace carregado:

```bash
ros2 run control kls_control_node.py --ros-args \
  --params-file config/pampas_params.yaml \
  -p use_sim_time:=true \
  -r path:=/kls_test/path \
  -r odom:=/orbslam/odom \
  -r velocity:=/vehicle/velocity \
  -r /tf_static:=/kls_test/tf_static
```

Mantenha o bag tocando com `ros2 bag play CAMINHO_DO_BAG --clock`. O auxiliar
não precisa de tempo simulado: copia o timestamp de entrada, sem consultar o
relógio local. Encerre outros publicadores de `/vehicle/velocity`.

Parâmetros de inicialização: `odom_topic`, `velocity_topic`, `test_speed`,
`reference_frame`, `path_topic`, `path_output_topic`, `tf_static_topic`,
`publish_identity_tf`, `control_frame`, `odom_frame`. As saídas não podem usar
os tópicos de entrada. Configure `publish_identity_tf:=false` para usar uma TF
calibrada; a identidade não representa uma calibração física do mapa.


### Tópicos padrão do controlador e remapeamentos

O runtime usa `path`, `odom`, `velocity`, `control`, `steering_arrow` e
`reference_path`, sem nomes de teste embutidos. Os novos launches normal e lifecycle
configuram por padrão:

| Argumento | Destino |
| --- | --- |
| `path` | `/kls_test/path` |
| `odom` | `/orbslam/odom` |
| `velocity` | `/vehicle/velocity` |
| `control` | `/control_test` |
| `steering_arrow` | `/steering_arrow_test` |
| `tf_static` | `/kls_test/tf_static` |
| `use_sim_time` | `true` |

Com o bag e o auxiliar em execução, use `ros2 launch control kls_control.launch.py`.
O launch não inicia outra instância do auxiliar. O launch lifecycle recebe os
mesmos argumentos e mantém as transições de configuração/ativação externas.
Para usar as entradas originais fora do teste, sobrescreva os argumentos:

```bash
ros2 launch control kls_control.launch.py path:=/path_concatenated \
  control:=/control tf_static:=/tf_static use_sim_time:=false
```

O novo bringup `amp_as_bringup_mapper_kls.launch.py` usa exatamente esse
remapeamento para integrar com o pipeline e com o atuador (`/control`).


Os dois launches recebem o arquivo de configuração por `pampas_params_path`,
assim como os launches de percepção. Por exemplo, a partir da raiz do workspace:

```bash
ros2 launch control kls_control.launch.py pampas_params_path:="$(pwd)/config/pampas_params.yaml"
```

O argumento do launch lifecycle tem o mesmo nome, permitindo que o bringup
repasse o arquivo global diretamente. Sem argumento, os launches usam o YAML
do pacote `control`.
