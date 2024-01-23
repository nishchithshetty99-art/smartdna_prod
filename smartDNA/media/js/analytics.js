function myMap() {

   var pinImage = new google.maps.MarkerImage("http://www.googlemapsmarkers.com/v1/009900/");
   var static_url = "/static/json/state_data.json?nocache=" + (new Date()).getTime();
   var tmp_state_data; 
   var tmp_data;
   var tmp_data2;
   var state_selected_curr = 'none';
   var state_selected_prev = 'none';
   var locations = [
      ['Bangalore', 12.9716,77.5946,'L1'],
      ['Mumbai', 19.076,72.877,'L1'],
      ['Hyderabad', 17.3850,78.4867,'L2'],
      ['Chennai', 13.0827,80.2707,'L2']
    ];

    var map = new google.maps.Map(document.getElementById('map'), {
      zoom: 4.6,
      center: new google.maps.LatLng(20.5937,78.9629),
    });

    var marker,i;

    map.data.loadGeoJson(static_url);
    map.data.setStyle({
  fillColor: 'gray',
  fillOpacity: 0.35,
  strokeWeight: 1
});

  map.data.addListener('click', function(event) {
  map.data.overrideStyle(event.feature, {fillColor: 'green'});
  var state_val = document.getElementById("region").value
  if( state_val.indexOf(event.feature.getProperty('state')) >= 0){
   
   }

  else {

  document.getElementById("region").value += event.feature.getProperty('state') + ",";

}
  
});

 
  map.data.addListener('rightclick', function(event) {

  map.data.overrideStyle(event.feature, {fillColor: 'gray'});
  var str = document.getElementById("region").value;
  var str_state = event.feature.getProperty('state');
  var newStr = str.replace(str_state+ ",", "");
  document.getElementById("region").value = newStr;

});



/*
    for (i = 0; i < locations.length; i++) {  

      if (locations[i][3] == 'L1') {
      marker = new google.maps.Marker({
        position: new google.maps.LatLng(locations[i][1], locations[i][2]),
        map: map,
        label : "A"
      }); }

      else if (locations[i][3] == 'L2') {
      marker = new google.maps.Marker({
        position: new google.maps.LatLng(locations[i][1], locations[i][2]),
        map: map,
        label : "B"

      });}

      google.maps.event.addListener(marker, 'click', (function(marker, i) {

        return function() {
          
          $.ajax({
          url: "/data_analytics/",
          type: "POST",
          data: {'lat': locations[i][1],'lon': locations[i][2]},
          cache: "false",
          dataType: "json",
          success: function(data) {
              console.log("This is working fine")
              document.getElementById("analyticsDataIn").innerHTML = String(data.in)
              document.getElementById("analyticsDataOut").innerHTML = String(data.out)
              tmp_data = data.in
              tmp_data2 = data.out
           },
          error:function(xhr, ajaxOptions, thrownError) {
              console.log("this is error")
                alert(xhr.status)
           }
          })
        }
      })(marker, i));
    }*/

}
